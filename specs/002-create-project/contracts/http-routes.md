# Contract: HTTP Routes

**Feature**: `002-create-project` | **Plan**: [../plan.md](../plan.md)

Server-rendered HTML, following the conventions of the
[001 contract](../../001-user-login/contracts/http-routes.md): "protected" means a valid session is
required, and messages have stable keys that tests use.

## Blueprint `projects`

### `GET /projects/new`
- **Access**: protected **and** `lead` in the session roles. Otherwise `403`; `admin` alone is not
  enough (FR-002).
- **Response**: `200`, a form that posts to `/projects`, with a CSRF token and these fields:

| Field | Control | Hint shown |
|---|---|---|
| `name` | text, required | Up to 100 characters |
| `description` | multi-line text, optional | Up to 1,000 characters |
| `sprint_length_weeks` | number, required, 1–52, starts empty | Whole weeks, from 1 to 52 |

The form does not mention GitHub (FR-006).

### `POST /projects`
- **Access**: as above, and requires a CSRF token.

| Condition | Status | Message key | Data change |
|---|---|---|---|
| Valid | `302` → `/projects/<id>` | flash `project_created` | one project, owned by the current user |
| Empty name | `200`, form shown again | field `project_name_required` | none |
| Name over 100 characters | `200`, form shown again | field `project_name_too_long` | none |
| Name already used by this owner | `200`, form shown again | field `project_name_taken`, with a link to the existing project | none |
| Description over 1,000 characters | `200`, form shown again | field `project_description_too_long` | none |
| Missing or invalid sprint length | `200`, form shown again | field `project_sprint_length_invalid` | none |
| Database error | `200`, form shown again | flash `project_save_failed` | rolled back |
| Not a Project Lead | `403` | — | none |
| No valid session | `302` → `/login` | flash `session_expired` (when the CSRF check fails or the 7 days have passed) | none |
| Valid session, missing or invalid CSRF token | `400` | — | none |

When the form is shown again, every field keeps exactly what the user typed. Each error appears next
to its field and is linked to it for screen readers (`aria-invalid`, `aria-describedby`). All field
errors are shown together.

Any extra form fields, such as an owner ID, are ignored.

### `GET /projects/<id>`
- **Access**: protected. No particular role is needed; ownership decides.
  **Changed by feature 004**: developers on the project can view it too, and the invite placeholder below is
  replaced by a working "People" section. See the [004 contract](../../004-email-invites/contracts/http-routes.md#changes-to-earlier-features).
- **Owner**: `200`, showing:
  - name, description (line breaks kept; omitted when empty), sprint length, owner's display name,
    and creation date in UTC;
  - an "Invite people" button that is disabled and labeled as not available yet. It is not inside a
    form and has no fields (FR-015);
  - a link back to `/` (a breadcrumb since [feature 005](../../005-ui-pass/contracts/ui.md#each-page));
  - since feature 003, the project's stories: see the
    [003 contract](../../003-add-stories/contracts/http-routes.md#blueprint-projects-addition-to-get-projectsid).
- **Anyone else, or no such project**: `404` with the standard not-found page, identical in both
  cases (FR-010).
- An ID that isn't a whole number, or is above 2147483647: `404`.

All user-entered text is HTML-escaped.

## Blueprint `dashboard`: additions to `GET /`

The page keeps everything from feature 001 and adds a **Your projects** section (FR-009):
(Since [feature 004](../../004-email-invites/contracts/http-routes.md#changes-to-earlier-features), "owns" below means "owns or is on".)

| User | Owns projects | Section shows |
|---|---|---|
| Project Lead | yes | list, newest first, each linking to its page; "Create project" link |
| Project Lead | no | "You don't have any projects yet." and "Create project" link |
| Anyone else | yes | list, newest first, each linking to its page |
| Anyone else | no | "You're not on any projects yet." |

## Changes to feature 001 behavior

These affect every form in the app (research R4):

| Situation | Before | After |
|---|---|---|
| Form submitted more than an hour after opening, session still valid | `400` | accepted |
| CSRF check fails and there is no valid session | `400` | `302` → `/login`, flash `session_expired` |
| CSRF check fails with a valid session | `400` | `400` (unchanged) |

## Logging

| Event | Level | Fields |
|---|---|---|
| `project_created` | INFO | user ID, project ID |
| `project_create_failed` | ERROR | user ID, error type |

Names and descriptions are never logged.
