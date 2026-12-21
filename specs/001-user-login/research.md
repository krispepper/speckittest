# Phase 0 Research: User Login & Role Visibility

**Feature**: `001-user-login` | **Date**: 2026-12-14 (updated 2026-12-21: roles `dev`/`lead`/`admin`, R12) | **Plan**: [plan.md](./plan.md)

Each section records one decision, why it was chosen, and what was rejected. Together they resolve
every open item in the plan's Technical Context.

## R1. Python runtime version

- **Decision**: Python 3.12.
- **Rationale**: Supported by the Vercel Python runtime and by every dependency below; a mature,
  widely available release for local development and CI.
- **Alternatives considered**: 3.13 (newer, but less certain across Vercel and binary wheels such as
  `psycopg[binary]`); 3.11 (works, but no reason to start a new project on an older release).

## R2. Google sign-in library

- **Decision**: Authlib's Flask OAuth client, registered against Google's OpenID Connect discovery
  document (`https://accounts.google.com/.well-known/openid-configuration`) with scopes
  `openid email profile`.
- **Rationale**: Authlib handles the `state` and `nonce` values, the code exchange, and ID-token
  signature and claim validation. That leaves the app to apply only its own rules: require
  `email_verified == true`, identify the user by `sub` (spec FR-002), and accept any hosted domain
  (FR-001). It stores its temporary `state` in the Flask session cookie, so it needs no server-side
  storage (Principle II). It is one small, pure-Python dependency (Principle V).
- **Alternatives considered**:
  - *Flask-Dance*: built around OAuth2 token storage. Its token-storage backends are more than needed
    for a sign-in-only flow, and it does less OIDC ID-token validation out of the box.
  - *google-auth + requests-oauthlib by hand*: more code to write and test in security-sensitive
    areas (state handling, token validation) for no benefit.
  - *Supabase Auth*: would move identity out of the Flask app. That conflicts with the
    constitution's Flask/MVC ownership of authentication and makes the role-at-login invariant
    harder to enforce in one transaction.

## R3. Session storage and the fixed 7-day lifetime

- **Decision**: Flask's default signed-cookie session (itsdangerous, signed with `SECRET_KEY`).
  Settings: `PERMANENT_SESSION_LIFETIME=7 days`,
  `SESSION_REFRESH_EACH_REQUEST=False`, `SESSION_COOKIE_SECURE=True`, `SESSION_COOKIE_HTTPONLY=True`,
  `SESSION_COOKIE_SAMESITE="Lax"`. The session holds `user_id`, `roles` (the list cached at login),
  `display_name`, and `login_at` (UTC epoch seconds). `session.permanent = True` is set in code at login (plain Flask has
  no `SESSION_PERMANENT` setting; that belongs to Flask-Session). A guard checks `login_at + 7 days > now` on
  every protected request, so the lifetime is fixed even if the cookie is re-issued.
- **Rationale**: A cookie session is fully stateless, which suits Vercel serverless (Principle II),
  and is built into Flask. Checking `login_at` on the server makes "fixed, not extended by activity"
  (FR-007) enforceable and testable, whatever the cookie expiry says. Caching roles in the session
  matches the clarification that role changes take effect at the next login (FR-003).
- **Known trade-off**: A signed cookie can't be revoked on the server. Logout clears it in the
  browser, but a copied cookie stays valid until its 7-day expiry. That is acceptable for this
  feature's threat model (HTTPS only, HttpOnly cookie). Server-side session revocation can be added
  later if needed (YAGNI).
- **Alternatives considered**:
  - *Server-side sessions in Postgres (Flask-Session)*: adds a database round-trip on every request
    and a dependency, with no requirement that needs it.
  - *In-memory or filesystem sessions*: forbidden by Principle II.
  - *Flask-Login* (not evaluated when this plan was first written; recorded 2026-12-21 for future
    reference): provides `login_user()` / `logout_user()`, `current_user`, and `@login_required`,
    but none of this feature's hard parts:
    - Google sign-in still needs Authlib (R2).
    - Roles and a `role_required` guard are not included.
    - The fixed 7-day lifetime (FR-007) still needs the `login_at` check, because Flask-Login has no
      absolute session expiry.
    - The "no session without a role" invariant (FR-003) is still custom.

    Its usual `user_loader` pattern reloads the user from the database on every request. That works
    against roles cached in the session at login (FR-003) and minimal per-request database use
    (Principle II); avoiding it means keeping the user data in the session anyway. Flask-Login would
    replace roughly 30 of the ~130 lines in `app/services/session_service.py` and `app/guards.py`
    while adding a dependency (Principle V).
  - **Accepted trade-off**: the custom session API is non-standard, so contributors must learn
    `session_service.py` and `guards.py` instead of a library most Flask developers already know.
  - **Revisit if**: "remember me" or fresh-login (re-authentication) checks are needed, server-side
    session revocation is added, or many Blueprints come to depend on a `current_user` object. At that
    point Flask-Login (or a similar library) likely pays for itself.

## R4. Database access, migrations, and pooling

- **Decision**: SQLAlchemy 2.x through Flask-SQLAlchemy, Alembic migrations through Flask-Migrate,
  and the `psycopg` (v3) driver. Connections go to Supabase's **Supavisor transaction pooler**
  (port 6543), with SQLAlchemy `NullPool` and psycopg `prepare_threshold=None`.
- **Rationale**: The constitution requires an ORM or parameterized queries, explicit migrations, and
  connection handling that suits serverless. `NullPool` stops each serverless instance from keeping
  idle connections, and Supavisor does the pooling across instances within free-tier limits.
  Turning off prepared statements is required when using a transaction-mode pooler.
- **Alternatives considered**: Raw `psycopg` with hand-written SQL plus hand-run SQL migration
  files: fewer dependencies, but no autogenerated migrations and more boilerplate for a schema that
  will grow. Supabase's direct connection (port 5432): risks running out of connections under
  serverless fan-out.

## R5. How roles are represented

- **Decision**: A `roles` table whose primary key is the role's text key (`name`: `dev`, `lead`,
  `admin`, the short keys the spec uses), with a `display_label` ("Developer", "Project Lead",
  "Administrator") plus `created_by_user_id` and `created_at`. The first migration seeds the three
  rows. `role_assignments.role` is a foreign key to `roles.name`, and the primary key of
  `role_assignments` is `(user_id, role)`. The code keeps only the three keys its logic needs as
  constants (`DEVELOPER = "dev"` for the default role, `PROJECT_LEAD = "lead"` for granting and the
  Project Lead list, `ADMINISTRATOR = "admin"` for the Administrator list); labels are always read
  from the table.
- **Rationale**: The project owner does not want roles hard-coded, and wants room to add roles
  later. The foreign key enforces valid roles, as the earlier `CHECK` did, but new roles need only a
  new row, not a schema change. A text key keeps `role_assignments`, session data and logs readable,
  and stays stable because keys are never renamed. The composite primary key still makes duplicate
  assignments impossible (edge case "Duplicate role entries").
- **Alternatives considered**:
  - *Fixed `Enum` in code with a `CHECK` constraint* (the earlier decision): simpler, but every new
    role needs a code change and a migration. Rejected at the owner's request.
  - *Integer surrogate key*: adds a join everywhere a role is read, and makes data and logs harder
    to read, with no benefit while keys never change.

## R6. Email uniqueness and case

- **Decision**: Lowercase emails in the service layer before storing or comparing them, and use a
  plain `UNIQUE` constraint on `users.email`. Compare the Project Lead and Administrator
  configuration lists case-insensitively the same way.
- **Rationale**: This meets FR-002 ("unique, case-insensitive"), FR-009 and FR-011 portably, so unit tests
  can run on SQLite while production uses Postgres. A Postgres-only `lower(email)` index or `citext`
  would make the test database behave differently from production.
- **Edge**: If a login's (lowercased) email belongs to a *different* `google_sub`, the login is
  aborted with an actionable error and no session is created. This is rare and happens only when
  Google reassigns an address.

## R7. Login provisioning as one transaction

- **Decision**: After Google confirms identity, `auth_service.complete_login(claims)` runs a single
  database transaction that does the following:
  1. Look up the user by `google_sub`. If found, update their email and display name. If not found,
     create them and add a `dev` assignment (`granted_via=default`).
  2. If the email is in the `PROJECT_LEAD_EMAILS` list, add `lead` (`granted_via=lead_list`) if it
     isn't there already (FR-009).
  3. If the email is in the `ADMIN_EMAILS` list, add `admin` (`granted_via=admin_list`) if it isn't
     there already (FR-011).
  4. Load the roles. If there are none, roll back nothing (the changes are valid), but return a
     *denied* result so no session is created.

  The route builds the session only from a successful result. Any database exception rolls back,
  is logged, and shows the "login failed" message.
  Steps 2 and 3 only ever insert; they never delete a role, so taking an email off a list revokes
  nothing. A listed new user ends up with `dev` plus the listed role(s), which is what "in addition
  to Developer" in FR-009 and FR-011 means.
- **Rationale**: This guarantees FR-003 and FR-004: no session can exist without at least one
  persisted role, and a failure in role assignment fails the whole login. It keeps the controller
  thin (Principle I).

## R8. Form protection (CSRF) for logout and role grants

- **Decision**: Use Flask-WTF's `CSRFProtect` (CSRF tokens only; no WTForms form classes). Logout
  and "grant Project Lead" are POST requests that require a valid token.
- **Rationale**: The grant screen changes data and must not be triggerable from another site
  (Principle III). `SameSite=Lax` already blocks most cross-site POSTs, but an explicit token is
  defense in depth and is easy to test. Writing CSRF protection by hand is error-prone.
- **Complexity note**: This is a new dependency, so it is justified in the plan's Complexity
  Tracking section, as the constitution requires.
- **Alternatives considered**: Relying only on `SameSite=Lax` (weaker on older browsers, and
  harder to show in tests); a hand-written session token (reinvents a well-tested library).

## R9. Testing strategy and coverage gate

- **Decision**: `pytest` + `pytest-cov`, with `--cov-fail-under=75` set in `pyproject.toml`.
  - **Unit tests** use an in-memory SQLite database whose schema is built by running the Alembic
    migrations (never `db.create_all()`), with SQLite foreign keys turned on
    (`PRAGMA foreign_keys=ON`). A drift check compares the migrated schema against the models.
    They mock the Authlib client
    (`authorize_redirect` / `authorize_access_token`) to return controlled ID-token claims. Nothing
    calls Google.
  - **Integration tests** (marked `@pytest.mark.integration`, optional locally) run migrations
    against a real Postgres database given in `TEST_DATABASE_URL` (a local Docker container or a
    Supabase branch) to check the schema and constraints.
- **Rationale**: Principle IV requires mocked external APIs and a 75% coverage floor. Using SQLite
  for unit tests keeps them fast and needs no setup. R6 avoids Postgres-only features so both
  databases behave the same.

## R10. Deployment on Vercel

- **Decision**: An `api/index.py` entry point imports `create_app()` and exposes `app`.
  `vercel.json` sends all paths to it. Migrations run from a developer machine or CI
  (`flask db upgrade`), never at request time. Logs go to stdout through Python `logging`, which
  Vercel collects.
- **Rationale**: This is the standard layout for the Vercel Python runtime. Running migrations
  outside requests avoids cold-start delays and race conditions (Principles II and V).

## R11. Configuration (environment variables)

- **Decision**: All secrets and settings come from the environment (see
  [contracts/environment.md](./contracts/environment.md)): `SECRET_KEY`, `DATABASE_URL`,
  `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `PROJECT_LEAD_EMAILS` and `ADMIN_EMAILS`. For local development,
  `.env.example` is committed and `.env` is gitignored. The app refuses to start if a required
  variable is missing.
- **Rationale**: Required by Principle III. Failing at startup makes misconfiguration obvious
  instead of silent (Principle V).

## R12. Administrator role from a configured email list (FR-011)

- **Decision**: A second optional environment variable, `ADMIN_EMAILS`, in the same format as
  `PROJECT_LEAD_EMAILS` (comma-separated; whitespace trimmed; case ignored; empty entries dropped).
  Both lists are parsed by one shared function in `auth_service` (`parse_email_list`). At login,
  `complete_login` adds `admin` with `granted_via='admin_list'` for a listed email (R7 step 3).
  `granted_via` names the list that granted a role (`lead_list` or `admin_list`) instead of a
  single `config_list` value, so each assignment records the exact source the spec lists for Role
  Assignment. Administrator is never granted in-app: the grant screen (FR-010) always inserts
  `lead`, and no route takes a role as input. Being an Administrator does not open the grant
  screen; that still needs `lead`. Administrator has no other permissions in this feature.
- **Rationale**: FR-011 asks for the same mechanism as FR-009, so reusing the parser and the
  login-transaction pattern adds no new dependency or moving part (Principle V). Keeping the list
  in the environment keeps addresses out of the repository (Principle III).
- **Alternatives considered**:
  - *One combined variable such as `ROLE_EMAILS=admin:a@x,lead:b@y`*: a new format to parse and
    document, and it would change the existing `PROJECT_LEAD_EMAILS` contract.
  - *Keep a single `granted_via='config_list'` and rely on the `role` column*: works, but the
    spec names the Project Lead list and the Administrator list as separate grant sources, and
    explicit values make audits and logs clearer at no cost.
  - *Granting Administrator on the in-app screen*: ruled out by FR-011.
