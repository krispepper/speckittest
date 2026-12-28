# Contract: HTTP Routes

**Feature**: `001-user-login` | **Plan**: [../plan.md](../plan.md)

The app serves server-rendered HTML; there is no JSON API in this feature. Each route belongs to a
Flask Blueprint (Principle I). "Protected" means the session guard applies: the user must be
logged in, have a non-empty `roles` list, and be within 7 days of `login_at`. Otherwise the session
is cleared and the user is sent to `GET /login` with a flash message.

Flash messages are part of the contract because tests check them. The exact wording can change, but
each message has a stable **key**, used in tests through a message catalogue.

## Blueprint `auth`

### `GET /login`
- **Access**: public.
- **If already logged in** (valid session): `302` → `/` (edge case "Already logged in").
- **Otherwise**: `200`, renders the login page with a "Sign in with Google" button that links to
  `/login/google`. It shows any flash message (for example `session_expired`, `login_cancelled`,
  `login_failed`, `no_role`, `email_unverified`).

### `GET /login/google`
- **Access**: public.
- **Response**: `302` to Google's authorization endpoint with `scope=openid email profile`, plus
  `state` and `nonce` (saved in the session by Authlib) and `redirect_uri` set to `/auth/callback`.
- **If Google can't be reached** (for example, the OIDC discovery document or the authorization
  setup fails): `302` → `/login`, flash `login_failed`, no session is created, and the failure is
  logged at ERROR with reason code `google_unreachable` (spec edge case "Identity provider outage").

### `GET /auth/callback`
- **Access**: public (Google redirects here).
- **Query**: `code`, `state` on success, or `error` (for example `access_denied`) on cancel.

| Condition | Result | Session after | Flash key |
|---|---|---|---|
| `error=access_denied` (user cancelled) | `302` → `/login` | none | `login_cancelled` |
| State mismatch / token exchange or validation fails / Google unreachable | `302` → `/login` | none | `login_failed` |
| `email_verified` is false or missing | `302` → `/login` | none | `email_unverified` |
| Email belongs to a different Google account | `302` → `/login` | none | `login_failed` |
| Database error during provisioning | `302` → `/login` | none (rolled back) | `login_failed` |
| User ends up with zero roles | `302` → `/login` | none | `no_role` |
| Success | `302` → `/`, or the project page the person came from ([changed by feature 004](../../004-email-invites/contracts/http-routes.md#changes-to-earlier-features)) | `user_id`, `display_name`, `roles`, `role_labels`, `login_at` | — |

Every failure row is logged at WARNING or ERROR with a reason code and never logs tokens
(Principle V).

### `POST /logout`
- **Access**: protected. Requires a CSRF token.
- **Response**: clears the session, `302` → `/login`, flash `logged_out`. Persisted data is kept
  (FR-007).
- Without a valid CSRF token: `400`, or `302` → `/login` with flash `session_expired` when there is
  no valid session ([changed by feature 002](../../002-create-project/contracts/http-routes.md#changes-to-feature-001-behavior)).

## Blueprint `dashboard`

### `GET /`
- **Access**: protected.
- **Response**: `200`, renders the **landing page**. It shows:
  - the user's `display_name`;
  - **every** role in `session["roles"]` by its display label (`session["role_labels"]`, read from the `roles` table at login) (for example "Developer",
    "Project Lead", "Administrator"), with no duplicates (FR-006, SC-002);
  - a logout button (a POST form with a CSRF token); since [feature 005](../../005-ui-pass/contracts/ui.md#every-page) it is in the top bar
    of every page, including error pages;
  - a link to `/roles/grant`, only if `lead` is in the session roles (not for `admin` alone).
- Unauthenticated, expired, or role-less session: `302` → `/login` (with flash `session_expired`
  when the session has expired).

## Blueprint `roles`

### `GET /roles/grant`
- **Access**: protected **and** `lead` in the session roles. `admin` alone does not give access.
- **Response**: `200`, a form with one `email` field and a CSRF token.
- Logged in without `lead` (for example a Developer, or an Administrator who is not also a Project
  Lead): `403` with a friendly error page.

### `POST /roles/grant`
- **Access**: as above, and requires a CSRF token.
- **Form fields**: `email` (required, trimmed, lowercased; must look like an email address; [stricter since feature 004](../../004-email-invites/contracts/http-routes.md#changes-to-earlier-features)).

| Condition | Status | Flash key | Data change |
|---|---|---|---|
| Invalid or empty email | `200` (form shown again) | `grant_invalid_email` | none |
| No user with that email | `200` (form shown again) | `grant_unknown_user` | none |
| Target already has `lead` | `302` → `/roles/grant` | `grant_already_has_role` | none |
| Success | `302` → `/roles/grant` | `grant_success` | insert `lead`, `granted_via='granted'`, `granted_by_user_id=current` |
| Database error | `200` (form shown again) | `grant_failed` | rolled back |
| Not a Project Lead | `403` | — | none |
| Missing or invalid CSRF token, valid session | `400` | — | none |
| Missing or invalid CSRF token, no valid session ([changed by feature 002](../../002-create-project/contracts/http-routes.md#changes-to-feature-001-behavior)) | `302` → `/login` | `session_expired` | none |

The grantee's new role appears only after their next login (FR-003).

The form has no role field: this route only ever grants `lead`. No route in this feature grants
`admin`; Administrators come only from the `ADMIN_EMAILS` list at login (FR-011).

## Errors

| Status | When | Page |
|---|---|---|
| `400` | CSRF failure with a valid session | Friendly error page with a link back to `/` |
| `403` | Logged in but missing the required role | Friendly "you don't have access" page |
| `404` | Unknown path | Friendly not-found page |
| `500` | Unhandled exception | Friendly error page; the exception is logged |
