# Research: Create Project

**Feature**: `002-create-project` | **Date**: 2026-12-28 | **Plan**: [plan.md](./plan.md)

The stack, hosting, session and testing decisions from feature 001 still apply
([001 research](../001-user-login/research.md)). This file covers only what is new. Items marked
**Verified** were checked by running the feature 001 code on 2026-12-28.

## R1. Where the feature lives

- **Decision**: Add a `projects` Blueprint (`/projects/...`) and a `project_service` module. The
  landing page stays in the `dashboard` Blueprint, which calls `project_service` for the list.
- **Rationale**: Principle I asks for one Blueprint per feature domain. Blueprints may not import
  each other, but any of them may call a service, so the landing page needs no new dependency.
- **Alternatives considered**: Putting the routes in `dashboard` mixes two domains. Moving the
  landing page into `projects` changes feature 001 for no benefit.

## R2. Unique names per owner (FR-004)

- **Decision**: Store the name as typed (trimmed) in `name`, and a comparison key in `name_key`,
  computed in Python as `name.strip().casefold()`. A database unique constraint covers
  `(owner_user_id, name_key)`.
- **Rationale**: Only a database constraint is safe when two requests arrive together. Computing the
  key in Python gives the same result on Postgres and on the SQLite used by unit tests, whose
  `lower()` handles only ASCII. `casefold()` can turn one character into up to three
  (**Verified**), so `name_key` allows 300 characters for a 100-character name.
- **Alternatives considered**: A unique index on `lower(name)` behaves differently on the two
  databases. The Postgres `citext` type needs an extension and has no SQLite equivalent. Checking in
  code alone allows a race.

## R3. Submitting the form twice (FR-013)

- **Decision**: Rely on the R2 constraint. A repeated submission has the same owner and name, so it
  can never create a second project. The "name already used" error includes a link to the existing
  project, so someone who double-clicked can go straight to it.
- **Rationale**: This meets FR-013 with no extra column, token or script. On an integrity error the
  service rolls back and looks up the existing project: if found, the result is a duplicate name;
  otherwise it is a save failure.
- **Alternatives considered**: A one-time submission token stored per project adds a column and logic
  for a case the constraint already covers. Disabling the button with JavaScript is not a guarantee,
  and the app has no JavaScript today.

## R4. Forms left open, and sessions that expire (spec edge case, FR-011)

- **Problem** (**Verified**): Flask-WTF checks the CSRF token before the login guard runs, and its
  tokens last one hour by default.
  - A valid user who submits a form after more than an hour gets the generic `400` page and loses
    what they typed.
  - A user whose session cookie has expired gets the same `400` page, not the login page with a
    "session expired" message that the spec requires.
- **Decision**:
  1. Set `WTF_CSRF_TIME_LIMIT = None`, so a token is valid for as long as its session. Sessions are
     already limited to 7 days.
  2. In the CSRF error handler, if there is no valid session, clear it, flash `session_expired`, and
     redirect to `/login`. With a valid session the response stays `400`.
- **Rationale**: Both are small changes to shared code and need no new dependency. Tokens remain
  signed and tied to the session, so protection against cross-site requests is unchanged.
- **Effect on feature 001**: Its forms (sign out, grant Project Lead) get the same improvement. Its
  contract row "missing CSRF token → `400`" still holds for logged-in users; without a valid session
  the response becomes a redirect to `/login`. The contract is recorded in
  [contracts/http-routes.md](./contracts/http-routes.md#changes-to-feature-001-behavior).
- **Alternatives considered**: Exempting the create route from the global check and validating by hand
  weakens a safe default. Keeping the one-hour limit fails FR-011.

## R5. Reading and checking form values

- **Decision**: Keep plain HTML forms, validated in `project_service`, as feature 001 does.
  - **Name**: trim, then require 1–100 characters.
  - **Description**: convert `\r\n` to `\n`, trim, allow up to 1,000 characters; store empty as NULL.
  - **Sprint length**: trim, require 1–4 ASCII digits, convert to a number, then require 1–52.
  - Every field is checked, so the user sees all problems at once.
- **Rationale**: Browsers send line breaks as two characters, which would otherwise count a
  1,000-character description as too long. Python's `int()` accepts values such as `1_0`, `+2` and
  non-Latin digits, so a strict digit check comes first.
- **No `maxlength` in the HTML**: browsers silently cut off pasted text at `maxlength`, while the spec
  wants an explanation. The limits are shown as hint text and checked on the server.
- **Alternatives considered**: WTForms classes are available through Flask-WTF but would add a second
  form style for three fields.

## R6. Hiding projects from other users (FR-010)

- **Decision**: Look up a project by ID **and** owner in one query. No match returns `404`, whether
  the project belongs to someone else or doesn't exist. IDs stay integers, and the route accepts at
  most 2147483647.
- **Rationale**: One query and one result means the two cases can't drift apart. A larger ID makes
  Postgres raise an out-of-range error, which would show as a `500` (**Verified**), so the route
  rejects it as `404` first.
- **Alternatives considered**: `403` for other people's projects reveals that they exist. Random IDs
  (UUIDs) make URLs harder to guess, but the owner check already protects the data, and feature 001
  uses integers.
- **Later**: Developer and Administrator access changes this one lookup function.

## R7. Who can create (FR-002)

- **Decision**: Reuse `@login_required` and `@role_required(PROJECT_LEAD)` on both the form and the
  submission, and hide the link using the roles cached in the session.
- **Rationale**: This matches the grant screen and the rule that roles are cached at login. Viewing
  and listing check ownership only, so an owner who loses the role keeps their projects.

## R8. Deleting an owner

- **Decision**: `owner_user_id` is NOT NULL with `ON DELETE RESTRICT`.
- **Rationale**: Every project must have exactly one owner (FR-005). The app has no way to delete
  users, so this only stops a manual database deletion from removing projects by accident.
- **Alternatives considered**: `CASCADE` silently deletes projects. `SET NULL` breaks FR-005.

## R9. Listing order and landing page cost

- **Decision**: Order by `created_at` descending, then `id` descending. No paging. The landing page
  now runs one database query per visit; feature 001's ran none.
- **Rationale**: The ID settles ties. The unique constraint starts with `owner_user_id`, so it also
  serves as the index for this query. The spec expects tens of projects per user.
- **If the query fails**: the existing `500` page is shown and the error is logged. A partly loaded
  page is not worth the extra code.

## R10. Showing the creation date

- **Decision**: Show the date in UTC and say so, for example "28 December 2026 (UTC)".
- **Rationale**: The server doesn't know the user's time zone, and an unlabeled date could look wrong
  in the evening in the Americas.
- **Alternatives considered**: Local time needs JavaScript or a stored preference.

## R11. Dependencies

- **Decision**: None added.
