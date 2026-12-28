# Implementation Plan: Create Project

**Branch**: `002-create-project` | **Date**: 2026-12-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/002-create-project/spec.md`

## Summary

A Project Lead can create a project with a name, an optional description, and a sprint length in
weeks. They become its only owner, see their projects on the landing page, and can open each one.
Nobody else can view it yet. The project page includes a disabled "Invite people" placeholder.

Technically, this adds one table (`projects`), one service (`project_service`), and one Blueprint
(`projects`) with three routes, and extends the landing page. A database constraint keeps names
unique per owner and also makes a double submission harmless. Two small changes to shared CSRF
handling make expired sessions and long-open forms behave as the spec requires. No new dependencies.

## Technical Context

**Language/Version**: Python 3.12 (unchanged)

**Primary Dependencies**: Existing only: Flask 3.x, Flask-SQLAlchemy + SQLAlchemy 2.x, Flask-Migrate,
Flask-WTF (CSRF only), psycopg 3 (research R11)

**Storage**: PostgreSQL on Supabase through the existing pooler settings; one new table in migration
`0002`. Unit tests use in-memory SQLite

**Testing**: pytest + pytest-cov, 75% floor; optional `-m integration` tests on real Postgres

**Target Platform**: Vercel Hobby, serverless Python runtime

**Project Type**: Server-rendered Flask web application with Jinja templates

**Performance Goals**: Landing page to created project in under 1 minute (SC-001). The app's own work
under 1 s p95 per request on a warm instance, as in feature 001

**Constraints**: Stateless handlers; within Vercel Hobby and Supabase free-tier limits; no JavaScript

**Scale/Scope**: About 1,000 users or fewer, tens of projects each at most; 1 new table, 3 new routes,
2 new templates, 1 extended page

No item is left as NEEDS CLARIFICATION. Decisions are in [research.md](./research.md).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against constitution v1.1.1.

| # | Principle / Gate | How this plan complies | Status |
|---|---|---|---|
| I | **MVC & Blueprints** | A self-contained `projects` Blueprint with thin routes; rules and queries live in `project_service`. The dashboard calls the service, never the other Blueprint (R1) | ✅ |
| II | **Stateless & managed persistence** | All data in Postgres through the ORM, with an explicit migration; no files, background work or in-memory state. The landing page gains one indexed query (R9) | ✅ |
| III | **Security-first** | Login and role guards on the form and its submission; owner check inside the lookup query (R6); CSRF on every POST, with tokens still signed and tied to the session (R4); output escaped. No secrets added, and no GitHub access in this feature | ✅ |
| IV | **Tests & 75% floor** | Unit tests cover every validation rule, contract row and failure path. The MVC boundary tests are extended to the new Blueprint, and an integration test checks the constraints on Postgres | ✅ |
| V | **Simplicity & explicit contracts** | No new dependencies, no submission tokens, no paging. Failures are logged and shown with a clear message | ✅ |
| — | **Branching & PR strategy** | Planned on `docs/002-create-project-plan`, created from `main` after spec PR #8 merged. Implementation will use `feat/002-create-project` after this plan merges | ✅ |
| — | **Pre-merge quality gate** | Run by hand; see [quickstart.md](./quickstart.md#pre-merge-checks) | ✅ |

**Gate result (before research)**: PASS.

**Re-check after Phase 1 design**: PASS. The design adds one table, one service and one Blueprint. The
invite placeholder is static page content required by FR-015, not a speculative abstraction.

## Project Structure

### Documentation (this feature)

```text
specs/002-create-project/
├── spec.md
├── plan.md              # This file
├── research.md          # Decisions R1–R11
├── data-model.md        # projects table, validation, service interface
├── quickstart.md        # Setup and validation scenarios
├── contracts/
│   └── http-routes.md   # Routes, messages, changes to feature 001 behavior
├── checklists/
│   └── requirements.md
└── tasks.md             # Created by /speckit-tasks
```

### Source Code (repository root)

```text
app/
├── __init__.py                   # CHANGE: register projects Blueprint; CSRF handler redirects without a valid session
├── config.py                     # CHANGE: WTF_CSRF_TIME_LIMIT = None (app and TestConfig)
├── messages.py                   # CHANGE: project_* messages
├── models/
│   ├── __init__.py               # CHANGE: export Project
│   └── project.py                # NEW: Project model
├── services/
│   └── project_service.py        # NEW: create_project, list_owned_projects, get_visible_project
├── projects/                     # NEW: Blueprint "projects"
│   ├── __init__.py
│   └── routes.py                 # GET /projects/new, POST /projects, GET /projects/<id>
├── dashboard/routes.py           # CHANGE: pass the user's projects to the page
└── templates/
    ├── base.html                 # CHANGE: styles for field errors and hints
    ├── dashboard/index.html      # CHANGE: "Your projects" section
    └── projects/
        ├── new.html              # NEW
        └── show.html             # NEW

migrations/versions/
└── 0002_create_projects.py       # NEW

tests/
├── conftest.py                   # CHANGE: make_project helper
├── unit/
│   ├── test_architecture.py      # CHANGE: add "projects" to the checked Blueprints
│   ├── test_config.py            # CHANGE: CSRF time limit
│   ├── test_csrf.py              # NEW: long-open forms and expired sessions
│   ├── test_dashboard_routes.py  # CHANGE: projects section
│   ├── test_models.py            # CHANGE: projects constraints
│   ├── test_project_service.py   # NEW
│   └── test_projects_routes.py   # NEW
└── integration/
    └── test_postgres_schema.py   # CHANGE: projects constraints on Postgres
```

**Structure Decision**: Keep the single Flask project and its MVC layout. The new feature follows the
shape of the `roles` feature: a Blueprint package, a service, a model and templates.

## Complexity Tracking

No constitution violations to justify.
