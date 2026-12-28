# Implementation Plan: UI Pass

**Branch**: `005-ui-pass` | **Date**: 2026-12-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/005-ui-pass/spec.md`

## Summary

Every existing page gets one clean, light style: a top bar, white panels on a gray background, compact
list rows and one accent color. Only templates and one stylesheet change, plus a few lines that tell
templates who is signed in. No route, rule, message, table or setting changes, and there are no new
packages or JavaScript. The look is shown in [mockups](./contracts/ui.md#mockups).

## Technical Context

**Language/Version**: Python 3.12 (unchanged); HTML and CSS

**Primary Dependencies**: Existing only: Flask 3.x and Jinja. No CSS framework, web fonts or icons (R1)

**Storage**: No changes and no migration

**Testing**: pytest + pytest-cov, 75% floor; browser checks of width, contrast and keyboard use

**Target Platform**: Vercel Hobby, serverless Python runtime; up-to-date browsers

**Project Type**: Server-rendered Flask web application with Jinja templates

**Performance Goals**: Every page, including a project with 300 stories, opens within 1 second (SC-005).
The styles add about 6 KB to each page before compression, and no extra requests or database queries

**Constraints**: No JavaScript; widths from 320 to 1,920 pixels; the contrast in FR-012

**Scale/Scope**: 11 page templates (4 of them error pages), 1 stylesheet, 2 shared snippets

No item is left as NEEDS CLARIFICATION. Decisions are in [research.md](./research.md).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against constitution v1.1.1.

| # | Principle / Gate | How this plan complies | Status |
|---|---|---|---|
| I | **MVC & Blueprints** | Changes stay in the views. No route gains logic; the signed-in name comes from the session service through one shared context function (R3) | ✅ |
| II | **Stateless & managed persistence** | No data, files or background work. The top bar reads only the session cookie | ✅ |
| III | **Security-first** | Permissions are unchanged. All output stays escaped, and the sign-out form keeps its CSRF token on every page. Hidden and missing pages still look the same (R4) | ✅ |
| IV | **Tests & 75% floor** | Existing tests keep checking behavior. New tests cover the top bar, breadcrumbs and one-main-action rule on every page | ✅ |
| V | **Simplicity & explicit contracts** | One hand-written stylesheet, no build step, no new packages | ✅ |
| — | **Branching & PR strategy** | Planned on `docs/005-ui-pass-plan`, created from `main` after spec PR #17 merged. Implementation will use `feat/005-ui-pass` after this plan merges | ✅ |
| — | **Pre-merge quality gate** | Run by hand; see [quickstart.md](./quickstart.md#pre-merge-checks) | ✅ |

**Gate result (before research)**: PASS.

**Re-check after Phase 1 design**: PASS. The design adds no table, service, Blueprint or package.

## Project Structure

### Documentation (this feature)

```text
specs/005-ui-pass/
├── spec.md
├── plan.md              # This file
├── research.md          # Decisions R1–R8
├── quickstart.md        # Validation scenarios
├── contracts/
│   └── ui.md            # Layout, components, colors and what each page shows
├── mockups/             # Pictures, and the stylesheet they were made with
├── finished/            # Pictures of the finished pages
├── checklists/
│   └── requirements.md
└── tasks.md             # Created by /speckit-tasks
```

There is no `data-model.md`, because no data changes.

### Source Code (repository root)

```text
app/
├── __init__.py                   # CHANGE: give templates the signed-in name (R3)
└── templates/
    ├── _styles.css               # NEW: all styles, included by base.html
    ├── _breadcrumbs.html         # NEW: links to the pages above
    ├── _form.html                # NEW: "describe" macro shared by two forms
    ├── base.html                 # CHANGE: top bar, messages, page width
    ├── auth/login.html           # CHANGE: centered panel
    ├── dashboard/index.html      # CHANGE: projects first; sign-out moves to the top bar
    ├── errors/{400,403,404,500}.html   # CHANGE: centered panel
    ├── projects/new.html         # CHANGE
    ├── projects/show.html        # CHANGE: stories, details and people panels
    ├── roles/grant.html          # CHANGE: same field style as other forms
    └── stories/{_points,new,show}.html # CHANGE

specs/001-user-login, 002-create-project, 003-add-stories/contracts/http-routes.md   # CHANGE: moved links and sign-out

tests/conftest.py                 # CHANGE: helper that ignores the CSRF token when comparing pages
tests/unit/
├── test_layout.py                # NEW: rules that apply to every page
├── test_auth_routes.py           # CHANGE: Developers list markup
├── test_dashboard_routes.py      # CHANGE: only where markup changes
├── test_people_routes.py         # CHANGE: compare not-found pages without the CSRF token
├── test_projects_routes.py       # CHANGE: same, and developer actions checked in the main area
└── test_stories_routes.py        # CHANGE: same
```

**Structure Decision**: Keep the single Flask project. Shared pieces sit at the top of `templates/` with a
leading underscore, like the existing `stories/_points.html`.

## Complexity Tracking

No constitution violations to justify.
