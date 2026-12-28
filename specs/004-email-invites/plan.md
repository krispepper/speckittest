# Implementation Plan: Email Invites

**Branch**: `004-email-invites` | **Date**: 2026-12-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/004-email-invites/spec.md`

## Summary

A project's owner invites developers by email from the project page. People with an account join
immediately; others stay pending until they sign in with the invited address. Developers on a project
can see it and its stories, and add stories. Owners can resend or cancel an invitation and remove a
developer.

Technically, this adds three tables, a `people_service` for the rules, a `mail_service` that sends
through the Gmail API as one Sprint Board account, and a `people` Blueprint with four POST routes. The
single project lookup from feature 002 is widened from "owner" to "owner or developer", which gives
developers access to stories too. Login turns pending invitations into memberships. No new packages.

## Technical Context

**Language/Version**: Python 3.12 (unchanged)

**Primary Dependencies**: Existing only: Flask 3.x, Flask-SQLAlchemy + SQLAlchemy 2.x, Flask-Migrate,
Flask-WTF (CSRF only), psycopg 3, `requests` (already installed for Google sign-in)

**External Service**: Gmail API, with the `gmail.send` permission on one dedicated account (research R1)

**Storage**: PostgreSQL on Supabase; three new tables in migration `0004`. Unit tests use in-memory
SQLite

**Testing**: pytest + pytest-cov, 75% floor, with Google faked; optional `-m integration` tests on real
Postgres; one manual check that a real email arrives

**Target Platform**: Vercel Hobby, serverless Python runtime

**Project Type**: Server-rendered Flask web application with Jinja templates

**Performance Goals**: Inviting takes under 30 seconds (SC-001). Pages that send no email stay under
1 s p95. Sending waits at most 10 s for Google before reporting that the email was not sent

**Constraints**: Stateless handlers, so email is sent during the request; Vercel Hobby and Supabase
free-tier limits; 500 messages a day for the Gmail account; no JavaScript

**Scale/Scope**: Tens of people per project, well under 100 emails a day; 3 new tables, 4 new routes,
1 extended page

No item is left as NEEDS CLARIFICATION. Decisions are in [research.md](./research.md). Sending
was confirmed with a real email from the Sprint Board account (R1).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Checked against constitution v1.1.1.

| # | Principle / Gate | How this plan complies | Status |
|---|---|---|---|
| I | **MVC & Blueprints** | A self-contained `people` Blueprint with thin routes; rules live in `people_service`, and all Google traffic in `mail_service` (R2). Blueprints share the project page through a service and template, not by importing each other (R8) | ✅ |
| II | **Stateless & managed persistence** | Memberships, invitations and sending limits are in Postgres with an explicit migration. No background work: email is sent in the request, after the data is saved (R4). No access token is kept between requests | ✅ |
| III | **Security-first** | Owner-only rules enforced in the service; access depends on Google's verified email, never on the link (R5, R6). Credentials come from environment variables and are never logged. The account can only send. Addresses are strictly checked so nobody can add recipients (R3) | ✅ |
| IV | **Tests & 75% floor** | Unit tests cover every rule, contract row and Google failure with a faked API. Integration tests check constraints and simultaneous invitations on Postgres | ✅ |
| V | **Simplicity & explicit contracts** | No new packages, queues or email templates. Failures are logged and shown to the owner | ✅ |
| — | **Complexity justification** | One new external service, the Gmail API, is required by FR-005 and FR-006. It is free and needs no domain (R1) | ✅ |
| — | **Branching & PR strategy** | Planned on `docs/004-email-invites-plan`, created from `main` after spec PR #14 merged. Implementation will use `feat/004-email-invites` after this plan merges | ✅ |
| — | **Pre-merge quality gate** | Run by hand; see [quickstart.md](./quickstart.md#pre-merge-checks) | ✅ |

**Gate result (before research)**: PASS.

**Re-check after Phase 1 design**: PASS. The third table, `invitation_emails`, is needed because the
sending limits must survive a cancelled or repeated invitation (R4).

## Project Structure

### Documentation (this feature)

```text
specs/004-email-invites/
├── spec.md
├── plan.md              # This file
├── research.md          # Decisions R1–R11
├── data-model.md        # Three tables, rules, service interfaces
├── quickstart.md        # Email account setup and validation scenarios
├── contracts/
│   ├── http-routes.md   # Routes, messages, changes to earlier features
│   └── email.md         # The email, its settings, and calls to Google
├── checklists/
│   └── requirements.md
└── tasks.md             # Created by /speckit-tasks
```

### Source Code (repository root)

```text
app/
├── __init__.py                   # CHANGE: register the people Blueprint
├── config.py                     # CHANGE: optional email settings
├── guards.py                     # CHANGE: remember a project link before login
├── messages.py                   # CHANGE: invite_*, invitation_* and developer_* messages
├── auth/routes.py                # CHANGE: go to the remembered project after login
├── models/
│   ├── __init__.py               # CHANGE: export the new models
│   └── membership.py             # NEW: ProjectMember, ProjectInvitation, InvitationEmail
├── services/
│   ├── auth_service.py           # CHANGE: accept pending invitations at login
│   ├── email_address.py          # NEW: address checks, moved from role_service and tightened
│   ├── mail_service.py           # NEW: send one email through the Gmail API
│   ├── people_service.py         # NEW: invite, resend, cancel, remove, accept, list
│   ├── project_page_service.py   # NEW: everything the project page shows
│   ├── project_service.py        # CHANGE: owner or developer can see a project
│   ├── role_service.py           # CHANGE: use email_address
│   ├── session_service.py        # CHANGE: store and read the remembered project
│   └── story_service.py          # CHANGE: comment only; access follows the project lookup
├── people/                       # NEW: Blueprint "people"
│   ├── __init__.py
│   └── routes.py
├── projects/routes.py            # CHANGE: use project_page_service
├── dashboard/routes.py           # CHANGE: list projects the user owns or is on
└── templates/
    ├── base.html                 # CHANGE: styles for the people section
    └── projects/show.html        # CHANGE: people, invite form, pending invitations

migrations/versions/
├── 0004_create_project_people.py # NEW
└── 0005_add_member_welcome.py    # NEW: when each developer was welcomed

scripts/
└── authorize_invite_email.py     # NEW: one-time Google approval for the email account

.env.example                      # CHANGE: email settings
specs/001-user-login/             # CHANGE: note on FR-006 in spec.md; environment.md and http-routes.md
specs/002-create-project/contracts/http-routes.md   # CHANGE: who can view; invite placeholder replaced
specs/003-add-stories/contracts/http-routes.md      # CHANGE: who can view and create

tests/
├── conftest.py                   # CHANGE: make_member, make_invitation, fake_gmail
├── unit/
│   ├── test_architecture.py      # CHANGE: add "people" to the checked Blueprints
│   ├── test_auth_routes.py       # CHANGE: redirect to the remembered project
│   ├── test_auth_service.py      # CHANGE: invitations accepted at login
│   ├── test_authorize_script.py  # NEW: the approval script, with a fake Google
│   ├── test_config.py            # CHANGE: email settings
│   ├── test_csrf.py              # CHANGE: expired session on the invite form
│   ├── test_dashboard_routes.py  # CHANGE: projects the user is on
│   ├── test_email_address.py     # NEW
│   ├── test_guards.py            # CHANGE: remember a project link before login
│   ├── test_mail_service.py      # NEW
│   ├── test_models.py            # CHANGE: constraints
│   ├── test_people_routes.py     # NEW
│   ├── test_people_service.py    # NEW
│   ├── test_project_service.py   # CHANGE: developer access
│   ├── test_projects_routes.py   # CHANGE: people section; placeholder tests removed
│   ├── test_roles_routes.py      # CHANGE: malformed addresses
│   └── test_stories_routes.py    # CHANGE: developer access
└── integration/
    └── test_postgres_schema.py   # CHANGE: constraints and simultaneous invitations
```

**Structure Decision**: Keep the single Flask project and its MVC layout, following the shape of
`projects` and `stories`.

## Complexity Tracking

No constitution violations to justify.
