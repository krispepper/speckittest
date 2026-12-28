# Implementation Plan: Add Stories

**Branch**: `003-add-stories` | **Date**: 2026-12-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/003-add-stories/spec.md`

## Summary

A project's owner can add stories to it, each with a title, an optional description, and optional
points from a fixed list. Stories are listed on the project page, newest first, and each has its own
page. Nobody else can see or create them yet.

Technically, this adds one table (`stories`), one service (`story_service`), and one Blueprint
(`stories`) with three routes nested under a project, and extends the project page. Access reuses the
project lookup from feature 002. Because two stories may share a title, a one-time form token stored
with each story prevents duplicates. No new dependencies.

## Technical Context

**Language/Version**: Python 3.12 (unchanged)

**Primary Dependencies**: Existing only: Flask 3.x, Flask-SQLAlchemy + SQLAlchemy 2.x, Flask-Migrate,
Flask-WTF (CSRF only), psycopg 3

**Storage**: PostgreSQL on Supabase through the existing pooler settings; one new table in migration
`0003`. Unit tests use in-memory SQLite

**Testing**: pytest + pytest-cov, 75% floor; optional `-m integration` tests on real Postgres

**Target Platform**: Vercel Hobby, serverless Python runtime

**Project Type**: Server-rendered Flask web application with Jinja templates

**Performance Goals**: Landing page to created story in under 1 minute (SC-001). The app's own work
under 1 s p95 per request on a warm instance, including a project page with 300 stories

**Constraints**: Stateless handlers; within Vercel Hobby and Supabase free-tier limits; no JavaScript

**Scale/Scope**: Up to a few hundred stories per project; 1 new table, 3 new routes, 2 new templates,
1 extended page

No item is left as NEEDS CLARIFICATION. Decisions are in [research.md](./research.md).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against constitution v1.1.1.

| # | Principle / Gate | How this plan complies | Status |
|---|---|---|---|
| I | **MVC & Blueprints** | A self-contained `stories` Blueprint with thin routes; rules and queries live in `story_service`. The project page calls the service, never the other Blueprint (R1) | ✅ |
| II | **Stateless & managed persistence** | All data in Postgres through the ORM, with an explicit migration. The form token is stored with the story, not in server memory (R2) | ✅ |
| III | **Security-first** | Login guard on every route; one project access check, used by all of them (R3); CSRF on every POST; output escaped. No secrets added, and no GitHub access in this feature | ✅ |
| IV | **Tests & 75% floor** | Unit tests cover every validation rule, contract row and failure path. The MVC boundary tests are extended to the new Blueprint, and integration tests check the constraints and simultaneous submissions on Postgres | ✅ |
| V | **Simplicity & explicit contracts** | No new dependencies, JavaScript or paging. The form token is the smallest reliable way to meet FR-009 (R2). Failures are logged and shown with a clear message | ✅ |
| — | **Branching & PR strategy** | Planned on `docs/003-add-stories-plan`, created from `main` after spec PR #11 merged. Implementation will use `feat/003-add-stories` after this plan merges | ✅ |
| — | **Pre-merge quality gate** | Run by hand; see [quickstart.md](./quickstart.md#pre-merge-checks) | ✅ |

**Gate result (before research)**: PASS.

**Re-check after Phase 1 design**: PASS. The design adds one table, one service and one Blueprint, and
nothing for the later Git, task or membership features.

## Project Structure

### Documentation (this feature)

```text
specs/003-add-stories/
├── spec.md
├── plan.md              # This file
├── research.md          # Decisions R1–R9
├── data-model.md        # stories table, validation, service interface
├── quickstart.md        # Setup and validation scenarios
├── contracts/
│   └── http-routes.md   # Routes, messages, change to the project page
├── checklists/
│   └── requirements.md
└── tasks.md             # Created by /speckit-tasks
```

### Source Code (repository root)

```text
app/
├── __init__.py                   # CHANGE: register the stories Blueprint
├── messages.py                   # CHANGE: story_* messages
├── models/
│   ├── __init__.py               # CHANGE: export Story
│   ├── mixins.py                 # NEW: created_at_utc, moved out of Project (R8)
│   ├── project.py                # CHANGE: use the mixin
│   └── story.py                  # NEW: Story model
├── services/
│   └── story_service.py          # NEW: create_story, list_project_stories, get_project_story
├── stories/                      # NEW: Blueprint "stories"
│   ├── __init__.py
│   └── routes.py                 # new, create and show, under /projects/<id>/stories
├── projects/routes.py            # CHANGE: pass the project's stories to its page
└── templates/
    ├── base.html                 # CHANGE: style the points list like other fields
    ├── projects/show.html        # CHANGE: "Stories" section
    └── stories/
        ├── new.html              # NEW
        └── show.html             # NEW

migrations/versions/
└── 0003_create_stories.py        # NEW

specs/002-create-project/contracts/
└── http-routes.md                # CHANGE: note that the project page now lists stories

tests/
├── conftest.py                   # CHANGE: make_story helper
├── unit/
│   ├── test_architecture.py      # CHANGE: add "stories" to the checked Blueprints
│   ├── test_csrf.py              # CHANGE: expired session on the story form
│   ├── test_models.py            # CHANGE: stories constraints
│   ├── test_projects_routes.py   # CHANGE: stories section
│   ├── test_stories_routes.py    # NEW
│   └── test_story_service.py     # NEW
└── integration/
    └── test_postgres_schema.py   # CHANGE: stories constraints and simultaneous submissions
```

**Structure Decision**: Keep the single Flask project and its MVC layout. The new feature follows the
shape of `projects`: a Blueprint package, a service, a model and templates.

## Complexity Tracking

No constitution violations to justify.
