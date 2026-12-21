# Implementation Plan: User Login & Role Visibility

**Branch**: `001-user-login` | **Date**: 2026-12-14 (updated 2026-12-21 for the Developer / Project Lead / Administrator roles) | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-user-login/spec.md`

## Summary

Users sign in with any Google account that has a verified email. They are identified by their
permanent Google account ID, and their user record and roles are saved in Supabase Postgres. On
first login a user gets **Developer** (`dev`). Emails in a configured Project Lead list also get
**Project Lead** (`lead`), emails in a configured Administrator list also get **Administrator**
(`admin`), and existing Project Leads can grant Project Lead (never Administrator) to other
registered users on a protected screen.
Login creates a session only after a single database transaction confirms the user has at least one
role. The roles are cached in a signed, stateless session cookie with a fixed 7-day lifetime, and
the landing page shows every role.

Technically, this is a Flask application factory with three Blueprints (`auth`, `dashboard`,
`roles`). Controllers are thin and call `auth_service` and `role_service`. Authlib provides Google
OpenID Connect, SQLAlchemy/Alembic run over the Supavisor transaction pooler, and the app deploys to
Vercel. Tests use pytest with Google mocked and a coverage floor of 75% or more.

## Technical Context

**Language/Version**: Python 3.12 (research R1)

**Primary Dependencies**: Flask 3.x, Authlib (Google OIDC; R2), Flask-SQLAlchemy + SQLAlchemy 2.x,
Flask-Migrate (Alembic), psycopg[binary] 3.x (R4), Flask-WTF (CSRF only; R8), requests (needed by
Authlib's Flask client). Dev only: pytest, pytest-cov, freezegun, python-dotenv.

**Storage**: PostgreSQL on Supabase (free tier) through the Supavisor transaction pooler on port
6543, with `NullPool` and prepared statements off (R4). The session lives in a signed cookie (R3).
Unit tests use SQLite in memory (R9).

**Testing**: pytest + pytest-cov with `--cov-fail-under=75`. Google is mocked at the Authlib client.
Optional `-m integration` tests run against real Postgres (R9).

**Target Platform**: Vercel Hobby, using the serverless Python runtime (R10). Users need a
modern web browser.

**Project Type**: Web application: a server-rendered Flask app with Jinja templates and no
separate frontend build.

**Performance Goals**: Login plus showing roles in under 30 s from start to finish (SC-001). The
app's own handling should be under 1 s p95 per request on a warm instance, apart from time spent
waiting on Google.

**Constraints**: Stateless handlers with no filesystem writes or in-memory sessions (Principle II);
stay within Vercel Hobby function limits and Supabase free-tier connection and storage limits; HTTPS
only; secrets only in environment variables; a fixed 7-day session (FR-007).

**Scale/Scope**: About 1,000 users or fewer (class or cohort scale), 3 seeded roles (`dev`, `lead`, `admin`), 3 tables (`users`, `roles`, `role_assignments`),
6 routes, 4 templates and 4 error pages.

No item is left as NEEDS CLARIFICATION. All are resolved in [research.md](./research.md).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle / Gate | How this plan complies | Status |
|---|---|---|---|
| I | **MVC & Blueprints**: app factory, scoped Blueprints, thin controllers | `create_app()` registers the `auth`, `dashboard` and `roles` Blueprints. Business rules live in `app/services/`, and data access in `app/models/`. Routes only parse input, call a service, and render or redirect. Blueprints never import each other's packages. The shared guards live in `app/guards.py`, outside every Blueprint, and depend only on `session_service` and the role key constants, so all three Blueprints can use them without import cycles | ✅ |
| II | **Stateless serverless & managed persistence** | Signed-cookie sessions; no filesystem writes; no background threads. Postgres on Supabase through the pooler with `NullPool`; Alembic migrations run outside requests | ✅ |
| III | **Security-first auth & secrets** | Google OIDC only, no passwords; `email_verified` required; `state` and `nonce` validated by Authlib. All secrets come from the environment, with `.env` gitignored and `.env.example` committed. The Project Lead and Administrator email lists are environment variables too, never committed (spec Assumptions). Secure, HttpOnly, SameSite=Lax cookies; CSRF on all POSTs. GitHub integration is not part of this feature | ✅ |
| IV | **Tests & a 75% coverage floor** | pytest-cov with `fail_under=75` in `pyproject.toml`. Unit tests cover services (provisioning, grants, expiry), guards, and every route row in the contract tables, with Google mocked. `tests/unit/test_architecture.py` checks the **MVC boundaries** by inspecting imports: routes never touch the database or models directly, Blueprints don't import each other, and services and models contain no HTTP handling | ✅ |
| V | **Simplicity, explicit contracts, reliability** | Roles are a small seeded table with a readable text key, referenced by a foreign key (R5); no server-side session store. Contracts are written down in `contracts/`. Every failure path is logged with a reason code and shown as a clear flash message | ✅ |
| — | **Pre-merge quality gate** (tests, coverage, no secrets staged) | Run by hand before merging, as constitution v1.1.1 allows (no CI required); see the quickstart's "Pre-merge checks". `.gitignore` adds `.env` and `__pycache__/` | ✅ |
| — | **Branching & Pull Request Strategy** (constitution v1.1.1) | This plan phase lives on `docs/001-user-login-plan` and merges to `main` through its own pull request with a merge commit. Its plan artifacts are `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md` and `tasks.md`. Implementation happens on `feat/001-user-login`, based on `main` after this pull request merges; its pull request links `spec.md`, names the phase, and reports test results and coverage (task T048). **Open item**: compared with `main`, this branch also carries `spec.md` requirement changes (the 2026-12-14 clarifications, FR-002 identity, FR-005 roles as data, FR-007 7-day sessions, FR-009–FR-011) and the constitution amendment to v1.1.1. The strategy requires requirement changes to reach `main` through a specification pull request, so those `spec.md` changes must merge through one before this pull request (the constitution amendment must at least be called out in this pull request's description) | ⚠️ PASS once the open item is resolved |
| — | **Complexity justification** for new dependencies | Each dependency is justified in research. Flask-WTF is the one optional addition and is recorded under Complexity Tracking | ✅ (justified) |

**Gate result (before research)**: PASS for Principles I–V. The branching gate depends on the open item above.

**Re-check after Phase 1 design** (repeated 2026-12-21 against constitution v1.1.1 after the role change): PASS. The data model (3 tables; three roles stored as seeded data), the contracts
(6 routes, server-rendered), and the quickstart add no new services, dependencies or stateful
parts. The Administrator list (FR-011) is one more optional environment variable parsed by the same
code as the Project Lead list, so it adds no dependency or stateful part either. The known trade-off that a signed cookie can't be revoked on the server is documented in
research R3 and doesn't break any principle.

## Project Structure

### Documentation (this feature)

```text
specs/001-user-login/
├── spec.md
├── plan.md              # This file
├── research.md          # Phase 0: decisions R1–R12
├── data-model.md        # Phase 1: users, roles, role_assignments, session and state flows
├── quickstart.md        # Phase 1: setup, automated gate, manual validation scenarios
├── contracts/
│   ├── http-routes.md   # Phase 1: routes, statuses, flash keys
│   └── environment.md   # Phase 1: environment variables and Google client setup
├── checklists/
│   └── requirements.md
└── tasks.md             # Phase 2 (/speckit-tasks; not created here)
```

### Source Code (repository root)

```text
api/
└── index.py                  # Vercel entry point: app = create_app()

app/
├── __init__.py               # create_app(): config, extensions, blueprints, error handlers, logging
├── config.py                 # Reads and validates environment variables (contracts/environment.md)
├── extensions.py             # db, migrate, oauth, csrf instances
├── models/
│   ├── __init__.py
│   ├── user.py               # User model
│   └── role.py               # Role + RoleAssignment models; DEVELOPER / PROJECT_LEAD / ADMINISTRATOR key constants
├── services/
│   ├── __init__.py
│   ├── auth_service.py       # complete_login(claims) → LoginResult (R7); Project Lead and Administrator list parsing (R12)
│   ├── role_service.py       # grant_project_lead(granter_id, email) → GrantResult
│   └── session_service.py    # start_session / validate_session (7-day fixed, roles non-empty) / end_session
├── guards.py                 # @login_required, @role_required(PROJECT_LEAD); shared by all Blueprints
├── auth/                     # Blueprint "auth": /login, /login/google, /auth/callback, /logout
│   ├── __init__.py
│   └── routes.py
├── dashboard/                # Blueprint "dashboard": GET / (landing page with roles)
│   ├── __init__.py
│   └── routes.py
├── roles/                    # Blueprint "roles": GET/POST /roles/grant
│   ├── __init__.py
│   └── routes.py
├── messages.py               # Flash message catalogue (stable keys → text)
└── templates/
    ├── base.html
    ├── auth/login.html
    ├── dashboard/index.html
    ├── roles/grant.html
    └── errors/{400,403,404,500}.html

migrations/                   # Alembic (Flask-Migrate); initial revision creates users, roles and role_assignments and seeds dev/lead/admin

tests/
├── conftest.py               # app factory with test config, SQLite DB, mocked OAuth client, logged-in client helpers
├── unit/
│   ├── test_architecture.py  # MVC boundary checks (Principle IV)
│   ├── test_config.py
│   ├── test_models.py        # constraints, ON DELETE rules, migration drift check
│   ├── test_guards.py
│   ├── test_auth_service.py
│   ├── test_role_service.py
│   ├── test_session_service.py
│   ├── test_auth_routes.py
│   ├── test_dashboard_routes.py
│   └── test_roles_routes.py
└── integration/
    └── test_postgres_schema.py   # @pytest.mark.integration

.env.example
.gitignore                    # adds .env, __pycache__/, .venv/, .coverage, htmlcov/
pyproject.toml                # pytest and coverage settings (fail_under = 75, markers)
requirements.txt              # runtime dependencies (what Vercel installs)
requirements-dev.txt          # test and dev tools
vercel.json                   # sends all routes to api/index.py
```

**Structure Decision**: A single Flask project at the repository root. The `app/` package follows
MVC: `models/` holds the models, `templates/` the views, and the Blueprint folders hold the thin
controllers, with business logic in `services/`. Each feature area is its own Blueprint package.
`api/index.py` exists only to meet Vercel's entry-point convention. Tests are split into fast unit
tests (counted toward coverage) and optional Postgres integration tests.

## Complexity Tracking

| Item | Why needed | Simpler alternative rejected because |
|---|---|---|
| Flask-WTF dependency (CSRF only) | The grant screen and logout change state, and Principle III calls for explicit protection against cross-site requests | `SameSite=Lax` alone is weaker on older browsers and hard to prove in tests; a hand-written token check repeats a well-tested library and risks subtle mistakes |
| Signed cookie can't be revoked on the server (accepted trade-off, not a violation) | Keeps sessions stateless with no database lookup per request (Principle II) | A server-side session table adds a database round-trip to every request and a new dependency, which no current requirement needs |
