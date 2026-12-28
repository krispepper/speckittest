# Quickstart & Validation: Create Project

**Feature**: `002-create-project` | **Plan**: [plan.md](./plan.md)

How to run the feature and check that it meets the spec. Routes and messages are in
[contracts/http-routes.md](./contracts/http-routes.md), and the schema in
[data-model.md](./data-model.md).

## Prerequisites

- A working feature 001 setup: see the
  [001 quickstart](../001-user-login/quickstart.md). No new environment variables or packages.
- Two or three Google accounts: **A** (Project Lead), **B** (Developer only), and optionally **C**
  (Administrator, not Project Lead).

## Setup

```bash
flask --app app db upgrade      # adds the projects table (revision 0002)
```

## Pre-merge checks

```bash
pytest                          # unit tests; fails if coverage is below 75%
pytest -m integration --no-cov  # optional: real Postgres; use a disposable TEST_DATABASE_URL
```

The integration tests drop and recreate every table. Never point `TEST_DATABASE_URL` at a database
you want to keep.

**Expected**: all tests pass and total coverage is at least 75%.

## Run locally

```bash
SESSION_COOKIE_SECURE=false flask --app app run --debug
```

## Manual validation scenarios

| # | Steps | Expected result | Covers |
|---|---|---|---|
| 1 | Log in as **A** with no projects | "You don't have any projects yet." and a "Create project" link | US2-2, FR-009 |
| 2 | Open the form | Name, description and sprint length only; sprint length is empty | FR-001, FR-006, FR-014 |
| 3 | Submit a valid name, description and sprint length | The project page opens with a success message and the right details | US1-1, FR-007, FR-008 |
| 4 | Look for the invite option on that page | Disabled, and labeled as not available yet | US2-3, FR-015 |
| 5 | Create a second project with no description, then open `/` | Both are listed, newest first, and each link opens the right project | US1-2, US2-1 |
| 6 | Submit the first project's name again in different letter case with outer spaces | Error next to the name with a link to the existing project; everything typed is kept | US1-3, FR-004, FR-011 |
| 7 | Submit a name of only spaces with a 1,001-character description | Both errors shown together; nothing saved | FR-003, FR-011 |
| 8 | Submit sprint lengths `0`, `53`, `1.5` and empty (remove the browser's own checks with developer tools) | Rejected each time, with the 1–52 range explained | FR-014 |
| 9 | Double-click "Create project" | Exactly one project exists | FR-013 |
| 10 | Create a project named `<b>Test</b>` | Shown exactly as typed, not in bold | Edge: special characters |
| 11 | Log out and back in as **A** | All projects are still listed | FR-012, SC-002 |
| 12 | Log in as **B** and open `/` | "You're not on any projects yet." and no create link | US3-1 |
| 13 | As **B**, open `/projects/new` | `403` page | US3-2, FR-002 |
| 14 | As **B**, open A's project URL, then `/projects/999999` | The same not-found page both times | US2-4, FR-010 |
| 15 | As **C**, open `/projects/new` | `403` page | US3-2 |
| 16 | Logged out, open `/projects/new` and a project URL | Redirected to `/login` both times | US3-3 |
| 17 | As **A**, open the form, delete the session cookie in developer tools, then submit | Redirected to `/login` with "session expired"; nothing saved | Edge: session expires |

A form left open for over an hour, two simultaneous submissions, and database failures are covered by
automated tests.

SC-001 (under 1 minute from landing page to new project) is checked by timing scenario 3. SC-005 (90%
succeed on the first attempt) needs feedback from real users after release.
