# Quickstart & Validation: Add Stories

**Feature**: `003-add-stories` | **Plan**: [plan.md](./plan.md)

How to run the feature and check that it meets the spec. Routes and messages are in
[contracts/http-routes.md](./contracts/http-routes.md), and the schema in
[data-model.md](./data-model.md).

## Prerequisites

- A working feature 002 setup: see the [002 quickstart](../002-create-project/quickstart.md). No new
  environment variables or packages.
- Two Google accounts: **A** (Project Lead) and **B** (any other user, ideally an Administrator).
- Two projects owned by **A**, called P1 and P2 below.

## Setup

```bash
flask --app app db upgrade      # adds the stories table (revision 0003)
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
| 1 | As **A**, open P1 | "There are no stories yet." and an "Add story" link; the invite placeholder is unchanged | US2-2, FR-010 |
| 2 | Choose "Add story" | Title, description and points; points start on "Not estimated" | FR-005 |
| 3 | Submit a title, a description with several lines, and 5 points | Back on P1 with a success message; the story is listed with "5 points" | US1-1, FR-007 |
| 4 | Open the story | Title, description with its line breaks, points, creator, date and project are right | US2-3, FR-011 |
| 5 | Add a story with only a title | Listed first, as "Not estimated" | US1-2, US2-1 |
| 6 | Add another story with the same title | Accepted; both are listed | Edge: same title |
| 7 | Submit a title of only spaces with a 5,001-character description | Both errors shown together; everything typed is kept; nothing saved | US1-3, FR-008 |
| 8 | Change a points option to `4` with developer tools and submit it | Rejected with an explanation | FR-005 |
| 9 | Double-click "Add story" on the form | Exactly one story exists | FR-009 |
| 10 | After adding a story, go Back, change the title and submit | The form explains that a story was already added; submitting again adds the second | FR-009, research R2 |
| 11 | Add a story titled `<b>Test</b>` | Shown exactly as typed, not in bold | Edge: special characters |
| 12 | Open P2, then P1's story address with P2's ID in place of P1's | P2 lists none of P1's stories; the changed address shows the not-found page | US2, SC-002 |
| 13 | Log out and back in as **A** | All stories are still listed | FR-013 |
| 14 | As **B**, open P1's story form and one of its stories, then `/projects/999999/stories/new` | The same not-found page every time | US3-1, FR-002, FR-012 |
| 15 | Logged out, open P1's story form and one of its stories | Redirected to `/login` both times | US3-2 |
| 16 | As **A**, open the form, delete the session cookie in developer tools, then submit | Redirected to `/login` with "session expired"; nothing saved | Edge: session expires |

Depending on the browser, going Back in scenario 10 may load a fresh form. In that case the second
story is simply added, which is also correct.

Simultaneous submissions, database failures, direct submissions by other users, and an owner who has
lost the Project Lead role are covered by automated tests.

SC-001 (under 1 minute from landing page to new story) is checked by timing scenario 3. SC-005 (90%
succeed on the first attempt) needs feedback from real users after release.
