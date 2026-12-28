# Contract: HTTP Routes

**Feature**: `003-add-stories` | **Plan**: [../plan.md](../plan.md)

Server-rendered HTML, following the conventions of the
[001](../../001-user-login/contracts/http-routes.md) and
[002](../../002-create-project/contracts/http-routes.md) contracts: "protected" means a valid session
is required, and messages have stable keys that tests use.

## Access to every route below

| Who | Response |
|---|---|
| No valid session | `302` → `/login` |
| Logged in, but can't see the project, whatever their roles | `404` with the standard not-found page |
| No such project, or an ID that isn't a whole number or is above 2147483647 | the same `404` |
| Can see the project (in this feature, only its owner; since [feature 004](../../004-email-invites/contracts/http-routes.md#changes-to-earlier-features), also developers on it) | as described below; no role is needed |

## Blueprint `stories`

### `GET /projects/<project_id>/stories/new`
- **Response**: `200`, a form headed with the project's name that posts to
  `/projects/<project_id>/stories`. It has a CSRF token, a new hidden `form_token`, an "Add story"
  button, a link back to the project (a breadcrumb since [feature 005](../../005-ui-pass/contracts/ui.md#each-page)), and these
  fields:

| Field | Control | Hint shown |
|---|---|---|
| `title` | text, required | Up to 200 characters |
| `description` | multi-line text, optional | Up to 5,000 characters |
| `points` | drop-down, optional: Not estimated (selected), 1, 2, 3, 5, 8, 13, 21 | How big the story is compared with others |

### `POST /projects/<project_id>/stories`
- Requires a CSRF token.

| Condition | Status | Message key | Data change |
|---|---|---|---|
| Valid | `302` → `/projects/<project_id>` | flash `story_created` | one story, created by the current user |
| Same form and same content submitted again | `302` → `/projects/<project_id>` | flash `story_created` | none |
| Same form submitted again with different content | `200`, form shown again with a new `form_token` | flash `story_form_reused` | none |
| Empty title | `200`, form shown again | field `story_title_required` | none |
| Title over 200 characters | `200`, form shown again | field `story_title_too_long` | none |
| Description over 5,000 characters | `200`, form shown again | field `story_description_too_long` | none |
| Points not in the list | `200`, form shown again | field `story_points_invalid` | none |
| Database error | `200`, form shown again | flash `story_save_failed` | rolled back |
| Missing or malformed `form_token` | `400` | — | none |
| Can't see the project | `404` | — | none |
| No valid session | `302` → `/login` | flash `session_expired` (when the CSRF check fails or the 7 days have passed) | none |
| Valid session, missing or invalid CSRF token | `400` | — | none |

When the form is shown again, it keeps what the user typed and, except for `story_form_reused`, the
same `form_token`. An unlisted points value can't be shown in the drop-down, so that field returns to
"Not estimated". Each error appears next to its field and is linked to it for screen readers
(`aria-invalid`, `aria-describedby`). All field errors are shown together.

Project access is checked before `form_token` and the fields, so nothing reveals that a hidden project
exists. Extra form fields, such as a creator ID, are ignored.

### `GET /projects/<project_id>/stories/<story_id>`
- **Response**: `200`, showing the title, description (line breaks kept; omitted when empty), points or
  "Not estimated", creator's display name, creation date in UTC, and the project's name as a link back
  to it.
- No such story, or it belongs to another project: `404`.

All user-entered text is HTML-escaped.

## Blueprint `projects`: addition to `GET /projects/<id>`

The page keeps everything from feature 002, including the disabled invite placeholder, and adds a
**Stories** section above **People**:

| Project has stories | Section shows |
|---|---|
| yes | list, newest first: each title links to its story, followed by its points ("1 point", "5 points" or "Not estimated"); "Add story" link |
| no | "There are no stories yet." and "Add story" link |

## Messages

| Key | Text |
|---|---|
| `story_created` | Story added. |
| `story_form_reused` | You already added a story from this form. To add this one as well, choose Add story again. |
| `story_save_failed` | We couldn't save your story. Please try again. |
| `story_title_required` | Enter a title. |
| `story_title_too_long` | Shorten the title to 200 characters or fewer. |
| `story_description_too_long` | Shorten the description to 5,000 characters or fewer. |
| `story_points_invalid` | Choose points from the list, or leave the story not estimated. |

## Logging

| Event | Level | Fields |
|---|---|---|
| `story_created` | INFO | user ID, project ID, story ID (new stories only) |
| `story_create_failed` | ERROR | user ID, project ID, error type |

Titles and descriptions are never logged.
