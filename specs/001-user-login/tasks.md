---

description: "Task list for User Login & Role Visibility"
---

# Tasks: User Login & Role Visibility

**Input**: Design documents from `/specs/001-user-login/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. Constitution Principle IV (NON-NEGOTIABLE) requires automated tests with
Google mocked and at least 75% unit-test coverage. Within each story, write the tests first and
make sure they fail before implementing.

**Organization**: Tasks are grouped by user story. Requirements FR-009 (Project Lead list), FR-010
(granting Project Lead) and FR-011 (Administrator list) have no story of their own in the spec.
They are tracked under **US2**, because they are how users get multiple roles to view.

**Task IDs**: T050–T051 were added on 2026-12-21 for FR-011 (the Administrator list). They sit in
the phase where they run, next to the matching FR-009 tasks; existing IDs were not renumbered so
earlier references stay valid.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: The user story the task belongs to (US1, US2, US3)
- Paths are relative to the repository root and follow the layout in plan.md (`app/`, `tests/`,
  `migrations/`, `api/`)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project skeleton, dependencies, tooling and deployment wiring

- [ ] T001 Create the package skeleton from plan.md with empty `__init__.py` files: `app/`, `app/models/`, `app/services/`, `app/auth/`, `app/dashboard/`, `app/roles/`, `app/templates/{auth,dashboard,roles,errors}/`, `tests/`, `tests/unit/`, `tests/integration/`, `api/`
- [ ] T002 Create `requirements.txt` with pinned runtime dependencies from plan.md Technical Context: Flask 3.x, Authlib, requests, Flask-SQLAlchemy, SQLAlchemy 2.x, Flask-Migrate, `psycopg[binary]` 3.x, Flask-WTF
- [ ] T003 [P] Create `requirements-dev.txt` (`-r requirements.txt` plus pytest, pytest-cov, freezegun, python-dotenv)
- [ ] T004 [P] Create `pyproject.toml` with pytest settings (`testpaths = ["tests"]`, an `integration` marker, `addopts = "-m 'not integration' --cov=app --cov-report=term-missing"`) and `[tool.coverage.report] fail_under = 75`, as in research R9
- [ ] T005 [P] Create `.gitignore` (`.env`, `__pycache__/`, `*.pyc`, `.venv/`, `.coverage`, `htmlcov/`, `.pytest_cache/`) and untrack the committed bytecode with `git rm --cached .specify/scripts/python/__pycache__/*.pyc`
- [ ] T006 [P] Create `.env.example` listing every variable from `specs/001-user-login/contracts/environment.md` with placeholder values (no real secrets)
- [ ] T007 [P] Create the Vercel entry point `api/index.py` (`from app import create_app; app = create_app()`) and `vercel.json` sending all routes to `api/index.py`, as in research R10

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Configuration, extensions, models, schema, sessions and guards that every story needs

**⚠️ CRITICAL**: No user-story work can begin until this phase is complete

- [ ] T008 Implement `app/config.py`: read the variables in `contracts/environment.md`; raise a `ConfigError` naming any missing required variable; set the session cookie settings from research R3 (`PERMANENT_SESSION_LIFETIME=timedelta(days=7)`, `SESSION_REFRESH_EACH_REQUEST=False`, `SESSION_COOKIE_SECURE` (default true), `SESSION_COOKIE_HTTPONLY`, `SESSION_COOKIE_SAMESITE="Lax"`); set `SQLALCHEMY_ENGINE_OPTIONS` to `poolclass=NullPool` and `connect_args={"prepare_threshold": None}` for Postgres URLs (research R4); provide a `TestConfig` (SQLite in memory, dummy secrets, `WTF_CSRF_ENABLED=False` by default, `SESSION_COOKIE_SECURE=False`)
- [ ] T009 [P] Create `app/extensions.py` with module-level `db = SQLAlchemy()`, `migrate = Migrate()`, `oauth = OAuth()`, `csrf = CSRFProtect()`
- [ ] T010 [P] Create `app/messages.py`, a catalogue mapping each flash key in `contracts/http-routes.md` (`session_expired`, `login_cancelled`, `login_failed`, `email_unverified`, `no_role`, `logged_out`, `grant_invalid_email`, `grant_unknown_user`, `grant_already_has_role`, `grant_success`, `grant_failed`) to user-facing text and a flash category, plus a `flash_message(key)` helper
- [ ] T011 [P] Implement `app/models/role.py`: the `Role` model for data-model.md `Role.name`, `Role.display_label`, `Role.created_by_user_id` and `Role.created_at`; the key constants `DEVELOPER = "dev"`, `PROJECT_LEAD = "lead"` and `ADMINISTRATOR = "admin"` (no labels in code); and the `RoleAssignment` model for data-model.md `RoleAssignment.user_id`, `RoleAssignment.role` (foreign key to `roles.name`), `RoleAssignment.granted_via`, `RoleAssignment.granted_by_user_id` and `RoleAssignment.granted_at`, including the composite primary key, the `CHECK` on `granted_via` (`default`, `lead_list`, `admin_list`, `granted`), and the "`granted_by_user_id` set if and only if `granted_via='granted'`" `CHECK`
- [ ] T012 [P] Implement `app/models/user.py`: the `User` model for data-model.md `User.id`, `User.google_sub`, `User.email`, `User.display_name`, `User.created_by_user_id`, `User.created_at` and `User.last_login_at`, with a `role_assignments` relationship (cascade delete) and a `roles` property returning the user's `Role` rows sorted by `name`, without duplicates; export `User`, `Role`, `RoleAssignment`, `DEVELOPER`, `PROJECT_LEAD` and `ADMINISTRATOR` from `app/models/__init__.py`
- [ ] T013 Create the three Blueprint objects in `app/auth/__init__.py` (`auth`), `app/dashboard/__init__.py` (`dashboard`) and `app/roles/__init__.py` (`roles`, `url_prefix="/roles"`), each importing its own `routes` module (empty for now: `app/auth/routes.py`, `app/dashboard/routes.py`, `app/roles/routes.py`)
- [ ] T014 Implement `create_app(config_object=None)` in `app/__init__.py`: load config (T008), initialise the extensions (T009), register the Google client on `oauth` with `server_metadata_url` set to Google's OIDC discovery URL and `client_kwargs={"scope": "openid email profile"}` (research R2), register the three Blueprints (T013), register handlers for 400 (including `CSRFError`), 403, 404 and 500 that render `errors/<code>.html` and log 500s, and configure `logging` to stdout at `LOG_LEVEL`
- [ ] T015 [P] Create `app/templates/base.html` (shows flashed messages, content block, minimal accessible markup) and `app/templates/errors/{400,403,404,500}.html` with friendly text and a link to `/`, as in contracts/http-routes.md "Errors"
- [ ] T016 Initialise Flask-Migrate (`flask --app app db init`) and write the first migration `migrations/versions/0001_create_users_roles_and_role_assignments.py`, creating the `users`, `roles` and `role_assignments` tables exactly as in data-model.md (every `User.*`, `Role.*` and `RoleAssignment.*` field, the unique constraints, foreign keys with ON DELETE behaviour, and CHECK constraints) and inserting the three seed rows (`dev`, `lead`, `admin`) from data-model.md **Role** "Seed data" (`downgrade` removes them with the table); check that `upgrade` and `downgrade` both run against SQLite. This migration is the **only** source of the test schema (see T019), so it must match the models exactly
- [ ] T017 Implement `app/services/session_service.py` using the session keys in data-model.md "Session data": `start_session(user, roles, now)` (clears the session first, stores role keys sorted and de-duplicated in `roles` and their `Role.display_label` values in the same order in `role_labels`, sets `session.permanent = True`); `validate_session(now) -> SessionStatus` (`VALID`, `ANONYMOUS`, `EXPIRED` when `now >= login_at + 7 days`, `INVALID` when keys are missing or `roles` is empty); `end_session()`; `current_roles()` and `current_role_labels()`
- [ ] T018 Implement `app/guards.py` (outside every Blueprint package; imports only `app.services.session_service` and `app.models.role.Role`, never a Blueprint): a `login_required` decorator that calls `validate_session` and, on `EXPIRED`, clears the session, flashes `session_expired` and redirects to `auth.login`; on `INVALID` it clears and redirects; on `ANONYMOUS` it redirects. Also a `role_required(role)` decorator (used after `login_required`) that aborts with 403 when `role` is not in `current_roles()`
- [ ] T019 Create `tests/conftest.py` with fixtures: `app` (`create_app(TestConfig)`, then build the schema with `flask_migrate.upgrade()` inside the app context and tear it down with `flask_migrate.downgrade(revision="base")`; **never** `db.create_all()`, so unit tests always run against the real migration; in-memory SQLite relies on Flask-SQLAlchemy's single shared connection (`StaticPool`) so the migrated schema stays visible to the tests; register a SQLAlchemy `connect` event listener that runs `PRAGMA foreign_keys=ON` for SQLite connections so `ON DELETE` rules are enforced), `client`, `db_session`, a `fake_google` fixture that patches `oauth.google.authorize_redirect` and `oauth.google.authorize_access_token` to return configurable `userinfo` claims (`sub`, `email`, `email_verified`, `name`) or raise, `make_user(email, roles, sub=...)`, `login_as(client, user, login_at=...)` (sets the session through `session_transaction`, including `role_labels` read from the seeded `roles` table), and `csrf_app` (CSRF turned on)
- [ ] T020 [P] Write `tests/unit/test_config.py`: a missing `SECRET_KEY`/`DATABASE_URL`/`GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` raises `ConfigError` naming the variable; `PROJECT_LEAD_EMAILS` and `ADMIN_EMAILS` are optional and default to empty; `SESSION_COOKIE_SECURE` defaults to true; a Postgres URL gets the `NullPool` and `prepare_threshold` options
- [ ] T021 [P] Write `tests/unit/test_models.py`: the migrated database contains exactly the three seeded roles `dev`/"Developer", `lead`/"Project Lead" and `admin`/"Administrator" with `created_by_user_id` NULL; inserting a duplicate `(user_id, role)` fails; an assignment whose `role` isn't in `roles` fails the foreign key; deleting a role that is assigned fails (ON DELETE RESTRICT); each of `default`, `lead_list`, `admin_list` and `granted` passes the `granted_via` CHECK and any other value (including the old `config_list`) fails it; `granted_via='granted'` without `granted_by_user_id` fails, and the reverse also fails; a duplicate `users.email` or `users.google_sub` fails; deleting a user deletes their `role_assignments` (ON DELETE CASCADE) and sets `granted_by_user_id`, `roles.created_by_user_id` and `users.created_by_user_id` to NULL where they pointed at that user (ON DELETE SET NULL), as in data-model.md `RoleAssignment.user_id`, `RoleAssignment.granted_by_user_id`, `Role.created_by_user_id` and `User.created_by_user_id`; a **drift check** using Alembic's `compare_metadata(MigrationContext.configure(connection), db.metadata)` on the migrated database returns no differences
- [ ] T022 [P] Write `tests/unit/test_session_service.py` using freezegun: `start_session` stores sorted, de-duplicated role keys with matching `role_labels`; `validate_session` returns `VALID` just before 7 days, `EXPIRED` at exactly 7 days, `INVALID` for empty roles or a missing `login_at`, and `ANONYMOUS` for an empty session; `end_session` clears all keys
- [ ] T023 [P] Write `tests/unit/test_architecture.py` to enforce Constitution Principle I's MVC boundaries, as Principle IV requires. It parses Python files with the standard-library `ast` module (no imports of the code under test) and fails when: (a) any `app/*/routes.py` imports `sqlalchemy`, `flask_sqlalchemy`, `app.extensions.db`, or anything from `app.models` other than the role key constants (`DEVELOPER`, `PROJECT_LEAD`, `ADMINISTRATOR`), or contains `db.session` or `.query` calls (controllers must call services instead); (b) a Blueprint package (`app/auth`, `app/dashboard`, `app/roles`) imports another Blueprint package; (c) `app/guards.py` imports any Blueprint package; (d) any module in `app/services/` or `app/models/` imports a Blueprint package or uses `render_template`, `redirect` or `request` (services stay free of HTTP handling; `flask.session` is allowed in `session_service.py`); (e) any module in `app/models/` imports `app/services/`. Each check reports the file and line that broke the rule. Until the routes exist the tests pass trivially; they then run on every `pytest`

**Checkpoint**: `pytest` runs and the foundational tests pass, including the MVC boundary checks (T023). The app starts, and the database schema migrates.

---

## Phase 3: User Story 1 - Sign In with Persistent Identity (Priority: P1) 🎯 MVP

**Goal**: A user signs in with Google (with a verified email), is created on first login with the
default Developer (`dev`) role, is recognised by Google account ID when they return, gets a 7-day session,
lands on `/`, and can log out without losing data.

**Independent Test**: With Google mocked, log in as a new user, then log out, then log in again with
the same `sub` and a different email letter case or a new address. There is one `users` row, the
email is updated, a `dev` assignment exists, and the session holds `user_id`, `roles`,
`login_at`. Manually: quickstart.md scenarios 1, 2, 3, 11 and 13.

### Tests for User Story 1 ⚠️ (write first; they must fail)

- [ ] T024 [P] [US1] Write `tests/unit/test_auth_service.py` (US1 cases): a new verified user is created with the lowercased email, `display_name` from `name` (falling back to the part before `@` when `name` is missing) and a single `dev` assignment with `granted_via='default'`; a returning user with the same `sub` keeps the same row, with `email`, `display_name` and `last_login_at` updated (spec edge case "Google account email changed"); an incoming email held by a different `sub` returns `EMAIL_CONFLICT` and changes nothing; `email_verified` false or missing returns `EMAIL_UNVERIFIED`
- [ ] T025 [P] [US1] Write `tests/unit/test_auth_routes.py` (US1 cases) covering every `/login`, `/login/google`, `/auth/callback` and `/logout` row in `contracts/http-routes.md` except `no_role` and database errors (those belong to US3): the login page renders; a logged-in visit to `/login` redirects to `/`; `/login/google` redirects through the mocked `authorize_redirect`; `/login/google` when the mocked `authorize_redirect` raises (Google unreachable) redirects to `/login` with `login_failed` and creates no session; a successful callback sets all five session keys and redirects to `/`; `error=access_denied` gives `login_cancelled`; a token-exchange exception gives `login_failed`; an unverified email gives `email_unverified`; an email already held by a different Google account (`EMAIL_CONFLICT`) gives `login_failed` and leaves no `user_id` or `roles` in the session; `POST /logout` clears the session, flashes `logged_out` and leaves the DB rows in place; `POST /logout` without a CSRF token (using `csrf_app`) returns 400
- [ ] T026 [P] [US1] Write `tests/unit/test_dashboard_routes.py` (US1 cases): an anonymous `GET /` redirects to `/login`; a logged-in `GET /` returns 200 and shows the display name and a logout form; a session with `login_at` 7 days old redirects to `/login` with the `session_expired` flash

### Implementation for User Story 1

- [ ] T027 [P] [US1] Create `app/templates/auth/login.html` (extends `base.html`; a "Sign in with Google" link to `auth.login_google`) and `app/templates/dashboard/index.html` (extends `base.html`; shows `display_name` and a POST logout form with `csrf_token()`)
- [ ] T028 [US1] Implement `complete_login(claims, now) -> LoginResult` in `app/services/auth_service.py` as described in research R7 and the data-model.md "Login" state flow. Statuses: `OK`, `EMAIL_UNVERIFIED`, `EMAIL_CONFLICT`, `DENIED_NO_ROLE`, `ERROR`. It looks up the user by data-model.md `User.google_sub`; creates or updates `User.email` (lowercased), `User.display_name` (with the fallback and 255-character cut in data-model.md) and `User.last_login_at`; on creation, leaves data-model.md `User.created_by_user_id` NULL (self sign-up) and inserts a data-model.md `RoleAssignment` with `role='dev'` and `granted_via='default'`; runs as one transaction; and on `SQLAlchemyError` rolls back, logs, and returns `ERROR`. The result carries `user` and the user's `Role` rows (key and `display_label`), loaded in the same transaction
- [ ] T029 [US1] Implement the `auth` routes in `app/auth/routes.py` following `contracts/http-routes.md`: `GET /login` (redirects to `/` when `validate_session` is `VALID`), `GET /login/google` (`oauth.google.authorize_redirect(url_for("auth.callback", _external=True))` inside try/except; on any error, log reason `google_unreachable` at ERROR, clear the session, flash `login_failed` and redirect to `/login`), `GET /auth/callback` (handles `error`, calls `authorize_access_token` inside try/except, passes `token["userinfo"]` to `complete_login`, calls `start_session` only on `OK`, otherwise clears the session and flashes the mapped key: `EMAIL_UNVERIFIED` → `email_unverified`, `EMAIL_CONFLICT` → `login_failed`), and `POST /logout` (`login_required` from `app.guards`, `end_session`, flash `logged_out`). Log every failure with a reason code at WARNING or ERROR, and never log tokens or claims beyond `sub`
- [ ] T030 [US1] Implement `GET /` in `app/dashboard/routes.py` with `@login_required` (imported from `app.guards`, not from the `auth` Blueprint), rendering `dashboard/index.html` with `display_name` from the session

**Checkpoint**: The US1 tests pass. A user can log in, return, and log out, and their identity persists (MVP).

---

## Phase 4: User Story 2 - View All Assigned Roles When Logged In (Priority: P1)

**Goal**: The landing page shows every role the user holds. Users can get multiple roles from the
configured Project Lead list (FR-009) and the configured Administrator list (FR-011), and existing
Project Leads can grant Project Lead (never Administrator) to others (FR-010).

**Independent Test**: With Google mocked, log in once as an email in `PROJECT_LEAD_EMAILS` (the
landing page shows "Developer" and "Project Lead"), once as an email in `ADMIN_EMAILS` ("Developer"
and "Administrator", no grant link) and once as a user who isn't listed (only "Developer"). As the
lead, grant B by email. B sees both roles after logging in again. Manually: quickstart.md scenarios
4–10 and 15–17.

### Tests for User Story 2 ⚠️ (write first; they must fail)

- [ ] T031 [P] [US2] Add the FR-009 cases to `tests/unit/test_auth_service.py`: `parse_email_list` splits on commas, trims, lowercases and drops empty entries; a listed email (in any letter case or with extra whitespace in the list) gets `lead` with `granted_via='lead_list'` plus `dev`; an unlisted email gets only `dev`; a listed user who already has `lead` gets no duplicate; a returning user whose email was removed from the list keeps `lead`
- [ ] T050 [US2] Add the FR-011 cases to `tests/unit/test_auth_service.py` (after T031, same file): an email in `ADMIN_EMAILS` (in any letter case or with extra whitespace in the list) gets `admin` with `granted_via='admin_list'` plus `dev`; an email in `ADMIN_EMAILS` only does **not** get `lead`, and an email in `PROJECT_LEAD_EMAILS` only does not get `admin`; an email on both lists gets `dev`, `lead` and `admin` (three rows, each with its own `granted_via`); a listed user who already has `admin` gets no duplicate; a returning user whose email was removed from `ADMIN_EMAILS` keeps `admin`
- [ ] T032 [P] [US2] Add the role-display cases to `tests/unit/test_dashboard_routes.py`: a session with `["dev"]` shows "Developer" and neither "Project Lead" nor "Administrator"; `["dev", "lead"]` shows both labels; `["admin", "dev", "lead"]` shows all three labels; a session with duplicate roles shows each label once; the "Grant Project Lead" link appears only when `lead` is in the session (not for `["admin", "dev"]`)
- [ ] T033 [P] [US2] Write `tests/unit/test_role_service.py`: granting to an existing user inserts `lead` (never any other role) with `granted_via='granted'` and `granted_by_user_id=<granter>`; the email lookup ignores letter case and surrounding whitespace; an unknown email returns `UNKNOWN_USER`; a target who already has the role returns `ALREADY_HAS_ROLE` with no new row; an invalid or empty email returns `INVALID_EMAIL`; a database error rolls back and returns `FAILED`
- [ ] T034 [P] [US2] Write `tests/unit/test_roles_routes.py` covering every `/roles/grant` row in `contracts/http-routes.md`: anonymous users are redirected to `/login`; Developer-only users and Administrators without `lead` (`["admin", "dev"]`) get 403 on GET and POST (FR-010, FR-011); a Project Lead GET returns 200 with a form; POST results show the form again or redirect, with the correct flash key for invalid email, unknown user, already has role, success and database error; POST without a CSRF token (using `csrf_app`) returns 400; after a grant, the grantee's existing session still lists only their old roles (FR-003)

### Implementation for User Story 2

- [ ] T035 [US2] Extend `app/services/auth_service.py`: add `parse_email_list(raw) -> frozenset[str]` (split on commas, trim, lowercase, drop empty entries; shared with T051), and in `complete_login` insert a data-model.md `RoleAssignment` with `role='lead'` and `granted_via='lead_list'` when the user's email is in the parsed `PROJECT_LEAD_EMAILS` and the role isn't already assigned (FR-009; this only ever adds the role)
- [ ] T051 [US2] Extend `complete_login` in `app/services/auth_service.py` (after T035, same file) for FR-011: parse `ADMIN_EMAILS` with `parse_email_list` and insert a data-model.md `RoleAssignment` with `role='admin'` and `granted_via='admin_list'` when the user's email is in it and the role isn't already assigned, in the same transaction as the other roles (research R7 step 3, R12). It only ever adds the role. Do not add any in-app path that grants `admin`
- [ ] T036 [US2] Update `app/dashboard/routes.py` and `app/templates/dashboard/index.html` to show every label in `current_role_labels()` (data-model.md `Role.display_label`, cached at login), each label once, plus a link to `roles.grant` only when `lead` is present (FR-006)
- [ ] T037 [US2] Implement `grant_project_lead(granter_id, email) -> GrantResult` in `app/services/role_service.py` following the data-model.md "Granting Project Lead" flow. Statuses: `GRANTED`, `INVALID_EMAIL`, `UNKNOWN_USER`, `ALREADY_HAS_ROLE`, `FAILED`. Normalise the email to match data-model.md `User.email`, and insert a data-model.md `RoleAssignment` with `role='lead'` (the only role it can grant; FR-011), `granted_via='granted'` and `granted_by_user_id=granter_id`. On `SQLAlchemyError`, roll back and log
- [ ] T038 [P] [US2] Create `app/templates/roles/grant.html` (extends `base.html`; a form with one `email` input and `csrf_token()`, posting to `roles.grant`)
- [ ] T039 [US2] Implement `GET /roles/grant` and `POST /roles/grant` in `app/roles/routes.py` with `@login_required` and `@role_required(PROJECT_LEAD)` (both imported from `app.guards`, not from the `auth` Blueprint): GET renders the form, and POST calls `grant_project_lead(session user_id, form email)`, then maps each `GrantResult` to the status and flash key in `contracts/http-routes.md`

**Checkpoint**: The US1 and US2 tests pass. Users with several roles see all of them, listed emails get Project Lead or Administrator at login, and Project Leads can grant Project Lead.

---

## Phase 5: User Story 3 - Prevent Login Without a Role (Priority: P1)

**Goal**: No session is ever created or kept without at least one role. A user with zero roles is
refused, a failure to assign the default role aborts the login, and a session without roles is
ended.

**Independent Test**: Delete all of a user's `role_assignments`, then log in with Google mocked: you
are redirected to `/login` with `no_role` and the session has no `user_id`. Make inserting the
Developer role fail: there is no session and no partial `users` row. Put an empty `roles` list in the
session and request `/`: the session is cleared and you are redirected. Manually: quickstart.md
scenario 12.

### Tests for User Story 3 ⚠️ (write first; they must fail)

- [ ] T040 [P] [US3] Add the US3 cases to `tests/unit/test_auth_service.py`: a returning user with zero assignments (and an email on neither list) returns `DENIED_NO_ROLE` and gets no new role; a forced `SQLAlchemyError` while inserting the default `dev` role returns `ERROR` and leaves **no** `users` row (the whole transaction rolled back)
- [ ] T041 [P] [US3] Add the US3 cases to `tests/unit/test_auth_routes.py`: a callback where `complete_login` returns `DENIED_NO_ROLE` redirects to `/login` with `no_role` and leaves no `user_id` or `roles` in the session; an `ERROR` result redirects with `login_failed` and no session; any session values present before the failed callback are cleared
- [ ] T042 [P] [US3] Write `tests/unit/test_guards.py`: `login_required` on a session with `roles=[]` or a missing `login_at` clears the session and redirects to `/login`; an expired session flashes `session_expired`; `role_required(PROJECT_LEAD)` returns 403 for a Developer-only session and for an `["admin", "dev"]` session, and allows a Project Lead

### Implementation for User Story 3

- [ ] T043 [US3] Harden `complete_login` in `app/services/auth_service.py`: after provisioning, load the persisted roles inside the same transaction; return `DENIED_NO_ROLE` when there are none (commit only the identity refresh and log at WARNING) (FR-003, SC-003). The rollback when the default role can't be added is already handled by T028's transaction and is tested in T040; don't re-implement it here
- [ ] T044 [US3] Update `GET /auth/callback` in `app/auth/routes.py` so that every non-`OK` result calls `end_session()` before redirecting (no partial or role-less session, and Authlib state is cleared), and maps `DENIED_NO_ROLE` to the `no_role` flash and `ERROR` to `login_failed`

**Checkpoint**: All three user stories pass their tests independently. The role requirement holds at login and on every protected request.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Postgres compatibility, security hardening, the coverage gate and end-to-end validation

- [ ] T045 [P] Write `tests/integration/test_postgres_schema.py` (`@pytest.mark.integration`, skipped unless `TEST_DATABASE_URL` is set): run the Alembic migrations against Postgres and check the constraints on every data-model.md `User.*`, `Role.*` and `RoleAssignment.*` field (unique `google_sub`/`email`/`display_label`, composite PK, the `role` foreign key, CHECK constraints, ON DELETE behaviour) and the three seed rows (`dev`, `lead`, `admin`), then `downgrade`
- [ ] T046 [P] Add security assertions to `tests/unit/test_auth_routes.py`: with production cookie settings, the `Set-Cookie` header after login includes `Secure`, `HttpOnly` and `SameSite=Lax`; with pytest `caplog`, the logs from a successful and a failed callback contain no access token, ID token or `GOCSPX` value
- [ ] T047 Run `pytest` and confirm total coverage is **≥ 75%** (Principle IV); add focused unit tests in `tests/unit/` for any service or guard branch left uncovered
- [ ] T048 Check the pre-merge gate in `specs/001-user-login/quickstart.md` ("Pre-merge checks"), run by hand as constitution v1.1.1 requires: no `.env` or secrets staged, the `.pyc` files untracked, and `git status` clean apart from intended changes. Then open the implementation pull request from `feat/001-user-login` (based on `main` after the plan pull request merged) following the constitution's Branching & Pull Request Strategy: link `specs/001-user-login/spec.md`, state that it is the implementation phase, report the test results and total coverage, and merge with a merge commit
- [ ] T049 Run the manual scenarios 1–17 in `specs/001-user-login/quickstart.md` locally against a Supabase (or local Postgres) database with real Google sign-in, then repeat scenarios 2, 4, 11 and 15 on a Vercel Preview deployment; record any differences as follow-up tasks

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies
- **Foundational (Phase 2)**: depends on Setup; **blocks all user stories**
- **US1 (Phase 3)**: depends on Foundational
- **US2 (Phase 4)**: depends on Foundational and on US1's `complete_login` (T028), the login route (T029) and the landing page (T030), which it extends
- **US3 (Phase 5)**: depends on Foundational and on US1's T028 and T029, which it hardens. It is independent of US2
- **Polish (Phase 6)**: depends on all three stories

### User Story Dependencies

```text
Setup → Foundational → US1 (MVP) ─┬─► US2 (roles display + FR-009/FR-011 lists + FR-010 grant)
                                  └─► US3 (role-required enforcement)
                                         └──── both ──► Polish
```

US2 and US3 can run in parallel once US1 is done. They touch the same two files
(`app/services/auth_service.py`, `app/auth/routes.py`) only in T035/T051/T043 and T044, so do those
edits one after another.

### Within Each User Story

- Tests first (they must fail), then templates, then services, then routes
- Services before the routes that call them (T028 → T029; T037 → T039)
- FR-011 after FR-009 in shared files (T031 → T050; T035 → T051)
- Tasks editing the same file run one after another, even across stories

### Parallel Opportunities

- **Setup**: T003–T007 together after T001/T002
- **Foundational**: T009, T010, T011, T012 together after T008; T015 alongside T013/T014; T020, T021, T022, T023 together after T019
- **US1**: T024, T025, T026, T027 together
- **US2**: T031, T032, T033, T034 together (T050 after T031); T038 alongside T035, T051, T036, T037
- **US3**: T040, T041, T042 together
- **Polish**: T045 and T046 together

---

## Parallel Example: User Story 1

```bash
# Tests and templates together (different files):
Task: "Write tests/unit/test_auth_service.py US1 cases (T024)"
Task: "Write tests/unit/test_auth_routes.py US1 cases (T025)"
Task: "Write tests/unit/test_dashboard_routes.py US1 cases (T026)"
Task: "Create app/templates/auth/login.html and dashboard/index.html (T027)"

# Then in order:
Task: "Implement complete_login in app/services/auth_service.py (T028)"
Task: "Implement auth routes in app/auth/routes.py (T029)"
Task: "Implement GET / in app/dashboard/routes.py (T030)"
```

## Parallel Example: User Story 2

```bash
Task: "FR-009 cases in tests/unit/test_auth_service.py (T031)", then "FR-011 cases (T050)"
Task: "Role display cases in tests/unit/test_dashboard_routes.py (T032)"
Task: "tests/unit/test_role_service.py (T033)"
Task: "tests/unit/test_roles_routes.py (T034)"
# then T035 → T051, T036, T037 (T038 alongside), T039
```

## Parallel Example: User Story 3

```bash
Task: "US3 cases in tests/unit/test_auth_service.py (T040)"
Task: "US3 cases in tests/unit/test_auth_routes.py (T041)"
Task: "tests/unit/test_guards.py (T042)"
# then T043 → T044
```

---

## Implementation Strategy

### MVP First (User Story 1 only)

1. Phase 1 Setup, then Phase 2 Foundational
2. Phase 3 US1: log in, be recognised when returning, log out
3. **Stop and validate**: run `pytest` and quickstart.md scenarios 1, 2, 3, 11 and 13
4. Optionally deploy a Vercel Preview to demo

### Incremental Delivery

1. Setup + Foundational → foundation ready
2. US1 → the MVP (each user has one role, Developer)
3. US2 → multiple roles visible; Project Leads and Administrators from the configured lists; the grant screen
4. US3 → the role requirement enforced at login and on every request
5. Polish → Postgres integration tests, security checks, the coverage gate, the quickstart run

### Notes

- Every constrained field is defined in `data-model.md`; tasks cite it instead of repeating it
- Flash keys and status codes come from `contracts/http-routes.md`; settings from `contracts/environment.md`
- Commit after each task or logical group; stop at any checkpoint to check the story on its own
