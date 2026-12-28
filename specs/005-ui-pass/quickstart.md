# Quickstart & Validation: UI Pass

**Feature**: `005-ui-pass` | **Plan**: [plan.md](./plan.md)

How to check that the new look meets the spec. What each page should show is in
[contracts/ui.md](./contracts/ui.md).

## Prerequisites

- A working feature 004 setup: see the [004 quickstart](../004-email-invites/quickstart.md). There are no new
  packages, settings or migrations.
- **A** owns a project with several stories, a developer **B**, and a pending invitation.

## Pre-merge checks

```bash
pytest                          # unit tests; fails if coverage is below 75%
pytest -m integration --no-cov  # optional: real Postgres; use a disposable TEST_DATABASE_URL
```

**Expected**: all tests pass and total coverage is at least 75%.

## Run locally

```bash
SESSION_COOKIE_SECURE=false flask --app app run --debug
```

## Manual validation scenarios

| # | Steps | Expected result | Covers |
|---|---|---|---|
| 1 | Open the sign-in page signed out | Centered panel, one main button, no name or Sign out | US2-4 |
| 2 | Sign in as **A** | Projects first, roles beside them; name and Sign out in the top bar | US2-1, US2-3 |
| 3 | Open the project | Stories first with points lined up; Details and People separate; Add story stands out | US1-1, US1-2 |
| 4 | Send again, cancel, invite, and remove someone | Each works as before and shows a message with a symbol | US1-2, US3-3, SC-001 |
| 5 | Open a story and the story form; use the links above the titles | They lead to the project and to the landing page | US2-2, FR-005 |
| 6 | Submit the story and project forms with mistakes, then correctly | Same style in both; mistakes marked and text kept | US3-1, US3-2 |
| 7 | As **B**, open the project for the first time, close the pop-up, and look at People | The pop-up matches the style; names only, with no gaps or disabled buttons | US1-3, US3-4 |
| 8 | Open a project with no stories or developers | The same empty messages as before, inside panels | US1-4 |
| 9 | Open `/projects/999999` and, as **B**, `/projects/new` | Error pages in the same style, with the top bar | FR-001, FR-004 |
| 10 | Sign out from an error page | Sign-in page with a message and no name | SC-003 |
| 11 | Repeat 2, 3 and 6 on a phone or a 320-pixel-wide window, and at 200% zoom | One column, stories first, no sideways scrolling | FR-011 |
| 12 | Repeat 3 and 6 using only Tab, Shift+Tab, Enter and Space | Everything can be reached in reading order, with a clear outline | FR-013 |
| 13 | Compare with [the mockups](./contracts/ui.md#mockups) | A close match | FR-006 to FR-009 |

SC-002 (find the stories, people and Add story within 10 seconds) and SC-006 (it looks cleaner) need a
person: show the project page to someone who hasn't seen it, and ask Kris for a second opinion.
