# Contract: HTTP Routes

**Feature**: `004-email-invites` | **Plan**: [../plan.md](../plan.md)

Server-rendered HTML, following the conventions of the
[001](../../001-user-login/contracts/http-routes.md),
[002](../../002-create-project/contracts/http-routes.md) and
[003](../../003-add-stories/contracts/http-routes.md) contracts.

## Blueprint `people`

All four routes are `POST`, need a CSRF token, and answer:

| Who | Response |
|---|---|
| No valid session | `302` → `/login`, flash `session_expired` when the CSRF check fails or the 7 days have passed |
| Can't see the project, no such project, or an impossible ID | `404`, standard page |
| Developer on the project, not its owner | `403`; nothing changes |
| Owner | as below. Success and flash messages come with `302` → `/projects/<project_id>` |

### `POST /projects/<project_id>/invitations`

Field: `email`.

| Condition | Response | Data change |
|---|---|---|
| Address has an account | flash `invite_added` | member added; any pending invitation deleted |
| Address has no account | flash `invite_sent` | invitation saved |
| Address already pending | as "send again" below | none |
| Empty or invalid | `200`, project page with field error `invite_email_invalid` | none |
| The owner's own address | `200`, field error `invite_self` | none |
| Already on the project | `200`, field error `invite_already_member` | none |
| Database error | `200`, project page, flash `invite_save_failed` | rolled back |

On a `200`, the form keeps what was typed. The error is linked to the field for screen readers.

When the person was added or invited but no email went out, a different message is shown:

| Email result | Person has an account | No account |
|---|---|---|
| Not sent | `invite_added_not_emailed` | `invite_not_emailed` |
| Less than a minute since the last one | `invite_added_not_emailed` | `invite_too_soon` |
| 50 already sent in 24 hours | `invite_added_not_emailed` | `invite_daily_limit` |

### `POST /projects/<project_id>/invitations/<invitation_id>/send`
Sends a pending invitation again (FR-003): `invite_sent`, or a message from the table above. If it is no longer
pending: flash `invitation_gone`.

### `POST /projects/<project_id>/invitations/<invitation_id>/cancel`
(FR-004) Flash `invitation_cancelled`, or `invitation_gone` if it is no longer pending.

### `POST /projects/<project_id>/developers/<user_id>/remove`
(FR-004) Flash `developer_removed`, or `developer_gone` if they aren't on the project.

A database error in any of these three shows flash `people_change_failed` and changes nothing.

## Changes to earlier features

| Route | Before | After |
|---|---|---|
| `GET /projects/<id>` | owner only | owner and developers on the project |
| `GET` and `POST` under `/projects/<id>/stories` | owner only | owner and developers on the project |
| `GET /` | lists owned projects | lists projects the user owns or is on, newest first, each once |
| `GET /projects/<id>` without a valid session | `302` → `/login` | the same, and the project is remembered |
| `GET /auth/callback`, successful login | `302` → `/` | `302` → the remembered project if there is one, otherwise `/` |
| `POST /roles/grant` | accepts some malformed addresses as "no user" | reports them as `grant_invalid_email` |

If the user can't see the remembered project, they get its normal `404`.

### People section of `GET /projects/<id>`

Replaces the disabled invite placeholder.

| Shown to | Content |
|---|---|
| Everyone who can view the project | developers' display names, or "No developers yet." The owner is already shown in the details above |
| Owner only | invite form; each developer's email and a "Remove" button; "Pending invitations" with each address and "Send again" and "Cancel" buttons (omitted when there are none) |

Names are listed under a **Developers** heading. The first time a developer opens the project with `GET`, the
page also shows a welcome pop-up with the project's and owner's names and a "Get started" button that closes
it (FR-015). It uses an HTML `<dialog>` and needs no JavaScript.

Every button names the person or address for screen readers.

## Messages

| Key | Text |
|---|---|
| `invite_added` | They're on the project now, and we've emailed them a link. |
| `invite_sent` | Invitation sent. They'll join when they sign in with that address. |
| `invite_added_not_emailed` | They're on the project now, but we couldn't email them. Please send them the project's link yourself. |
| `invite_not_emailed` | The invitation is saved, but we couldn't send the email. Please choose Send again in a minute. |
| `invite_too_soon` | We emailed that address less than a minute ago. Please wait before sending again. |
| `invite_daily_limit` | The invitation is saved, but you've reached today's limit of 50 emails. Please send it again tomorrow. |
| `invite_save_failed` | We couldn't save the invitation. Please try again. |
| `invite_email_invalid` | Enter a valid email address. |
| `invite_self` | That's your own address. You're already on this project as its owner. |
| `invite_already_member` | That person is already on this project. |
| `invitation_cancelled` | Invitation cancelled. |
| `invitation_gone` | That invitation is no longer pending. If the person has already joined, you can remove them from the project. |
| `developer_removed` | Removed from the project. Their stories are still here. |
| `developer_gone` | That person isn't on the project. |
| `people_change_failed` | Something went wrong and nothing was changed. Please try again. |

## Logging

| Event | Level | Fields |
|---|---|---|
| `developer_added`, `developer_removed` | INFO | owner ID, project ID, user ID |
| `invitation_saved`, `invitation_cancelled` | INFO | owner ID, project ID, invitation ID |
| `invitation_accepted` | INFO | user ID, project ID |
| `people_change_failed` | ERROR | owner ID, project ID, error type |
| `welcome_failed` | ERROR | user ID, project ID, error type |

Email events are in [email.md](./email.md#logging). Addresses, names, tokens and message text are never
logged.
