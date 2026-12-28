---

description: "Task list for UI Pass"
---

# Tasks: UI Pass

**Input**: Design documents from `/specs/005-ui-pass/`

**Prerequisites**: plan.md, spec.md, research.md, contracts/, quickstart.md

**Tests**: Included. Constitution Principle IV (NON-NEGOTIABLE) requires automated tests and at least
75% unit-test coverage. Write the new tests first and make sure they fail before implementing. Existing
tests prove that nothing else changed: edit one only where it checks markup that this plan changes, and
never weaken what it proves (research R8).

**Organization**: Tasks are grouped by user story. The whole stylesheet comes first, because every story
uses it. Pages look half finished between phases, which is fine: everything ships in one pull request.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: The user story the task belongs to (US1, US2, US3)
- Paths are relative to the repository root. "Contract" means `specs/005-ui-pass/contracts/ui.md`

---

## Phase 1: Setup

**Purpose**: Start from a known-good state

- [X] T001 On `feat/005-ui-pass`, created from `main` after the plan pull request merges, install `requirements-dev.txt` in a Python 3.12 virtual environment and run `pytest` to confirm the existing tests pass before any change. No new dependencies are added (research R1)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The styles and shared snippets that every page uses

**⚠️ CRITICAL**: No user-story work can begin until this phase is complete

- [X] T002 Create `app/templates/_styles.css` from `specs/005-ui-pass/mockups/styles.css`, and include it in the `<style>` element of `app/templates/base.html` in place of the current styles (research R2). It must come out of the template unescaped and unchanged
- [X] T003 [P] Create `app/templates/_breadcrumbs.html` with a macro that takes the pages above as names and addresses and renders the `<nav>` in the Contract's "Every page" table, escaping names (FR-005)

**Checkpoint**: `pytest` passes and pages use the new colors and fonts

---

## Phase 3: User Story 1 - Understand and Use a Project Page (Priority: P1) 🎯 MVP

**Goal**: The project page shows stories first, with details and people in their own panels.

**Independent Test**: Open a project with stories, developers and pending invitations as its owner and as a
developer. Each kind of information has its own titled panel, and every action still works. Manually:
quickstart.md scenarios 3, 4, 7 and 8.

### Tests for User Story 1 ⚠️ (write first; they must fail)

- [X] T004 [US1] Add cases to `tests/unit/test_projects_routes.py`: the "Stories", "Details" and "People" titles appear in that order in the page; a breadcrumb links to `/`; apart from the joining pop-up, "Add story" is the page's only main action, for owners and developers; "Remove" and "Cancel" have the undo style and "Send again" and "Send invitation" don't; points are in a label, with a different style for "Not estimated"; both empty messages appear inside their panels. Update the existing `_developers` helper there and the matching check in `tests/unit/test_auth_routes.py` for the new Developers markup

### Implementation for User Story 1

- [X] T005 [US1] Rebuild `app/templates/projects/show.html` as in the Contract's "Each page" and "People panel" and in `specs/005-ui-pass/mockups/project-owner.png`, keeping every form, address, `aria-label`, list class and condition. Wrap points in their label in `app/templates/stories/_points.html`. Restyle the joining pop-up without changing its content or how it closes (004 FR-015)

**Checkpoint**: T004 passes. The project page matches its mockups. This is the MVP

---

## Phase 4: User Story 2 - Find My Way Around (Priority: P1)

**Goal**: The same top bar on every page, projects first on the landing page, and a clean sign-in page.

**Independent Test**: Visit every page signed in. Each has the same top bar with the right name, a link to the
landing page, and a working Sign out. Manually: quickstart.md scenarios 1, 2, 5, 9 and 10.

### Tests for User Story 2 ⚠️ (write first; they must fail)

- [X] T006 [US2] Write `tests/unit/test_layout.py`, listing every page once and checking each one:
  - **Signed in**: landing, create project, project, add story, story, Grant Project Lead, and the 400, 403, 404 and 500 pages have one top bar with the link to `/`, the escaped display name, and one sign-out form with a CSRF token; each has one `<h1>` and at most one main action per panel
  - **Not signed in**: the sign-in page and a 404 have the top bar without a name or sign-out form; so does the sign-in page after a session expires and after signing out
  - **Database down**: the 500 page still shows the top bar
  - **Nothing unfinished** (FR-003): no page has a disabled control, a link to `#`, or "coming soon"
- [X] T007 [P] [US2] Add cases to `tests/unit/test_dashboard_routes.py`: "Your projects" comes before "Your roles"; "Create project" is the only main action and only for Project Leads; the sign-out form appears once
- [X] T008 [P] [US2] In `tests/unit/test_projects_routes.py`, `tests/unit/test_stories_routes.py` and `tests/unit/test_people_routes.py`, compare hidden and missing pages with the CSRF token's value removed and everything else identical (research R4), through one helper in `tests/conftest.py`. In `test_projects_routes.py`, check that developers see no forms or buttons inside the page's main area instead of the whole page. These keep passing before T009 and must still pass after it

### Implementation for User Story 2

- [X] T009 [US2] In `app/__init__.py`, add one context function giving templates `signed_in_name` when `validate_session()` is `VALID` (research R3). In `app/templates/base.html`, add the top bar, move messages above the page's content with their symbols (FR-010), and add a way for pages to choose the narrow width
- [X] T010 [US2] Rebuild `app/templates/dashboard/index.html` as in the Contract and `specs/005-ui-pass/mockups/home.png`, without its own sign-out form (after T009)
- [X] T011 [P] [US2] Rebuild `app/templates/auth/login.html` and `app/templates/errors/400.html`, `403.html`, `404.html` and `500.html` as centered panels, keeping their text and links
- [X] T012 [US2] Rebuild `app/templates/stories/show.html` with breadcrumbs, the description, and a details panel that keeps every item it has now

**Checkpoint**: Every page has the top bar, and T006–T008 pass

---

## Phase 5: User Story 3 - Fill In Forms and Read Messages Easily (Priority: P2)

**Goal**: Every form and message looks the same.

**Independent Test**: Submit each form with mistakes and then correctly. Fields, errors, buttons and messages
look the same everywhere. Manually: quickstart.md scenario 6.

### Tests for User Story 3 ⚠️ (write first; they must fail)

- [X] T013 [US3] Add cases to `tests/unit/test_layout.py` for the create project, add story, invite and Grant Project Lead forms: every visible field has a label and sits in the same field wrapper; form pages have breadcrumbs, no separate "Back to" link, and one main button, which submits the form; an owner's invite form has an ordinary button. Check that each kind of message has its own style and still has its text in the `role="status"` area

### Implementation for User Story 3

- [X] T014 [US3] Create `app/templates/_form.html` with the shared `describe` macro, taking the errors as an argument because imported macros can't see page variables, and use it in `app/templates/projects/new.html` and `app/templates/stories/new.html`. Rebuild both pages as in the Contract and `specs/005-ui-pass/mockups/form.png`, keeping field IDs, hints, error links and the line break after `<textarea>`
- [X] T015 [P] [US3] Rebuild `app/templates/roles/grant.html` with the same field style and breadcrumbs, keeping its text and message behavior

**Checkpoint**: All three stories work, and every page uses the new style

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T016 [P] Update the earlier contracts, linking to this feature's Contract: in `specs/001-user-login/contracts/http-routes.md`, the sign-out button moves from the landing page to the top bar of every page; in `specs/002-create-project/contracts/http-routes.md` and `specs/003-add-stories/contracts/http-routes.md`, breadcrumbs replace the separate "back" links. Mention this in the pull request description
- [X] T017 Remove styles that no template uses from `app/templates/_styles.css`, and check that every class used in `app/templates/` has a style or is there for a test
- [X] T018 Run `pytest` and confirm that every test passes and total coverage is **at least 75%**. Review the changes to existing tests in `tests/unit/` and confirm that none proves less than before (SC-001)
- [X] T019 In a real browser, check every finished page, including one with names and titles at their maximum lengths and a project with 300 stories: no sideways scrolling at 320, 375, 640, 895, 896, 1,280 and 1,920 pixels, no contrast below FR-012, and a visible outline on every control reached with Tab. Time the 300-story page for SC-005. Fix any problem in `app/templates/_styles.css`
- [ ] T020 Run the manual scenarios in `specs/005-ui-pass/quickstart.md`, compare each page with the mockups, get a second opinion for SC-002 and SC-006, and record any differences as follow-up tasks in `specs/005-ui-pass/tasks.md`
- [ ] T021 Run the "Pre-merge checks" in `specs/005-ui-pass/quickstart.md`, confirm no `.env` file or secret is staged, and open the implementation pull request from `feat/005-ui-pass`: link `specs/005-ui-pass/spec.md`, state that it is the implementation phase, report test results and coverage, list the existing tests that changed and why, include pictures of the finished pages, note that no migration or setting is needed, and merge with a merge commit after review

---

## Dependencies & Execution Order

### Phases

- **Setup** → **Foundational** → **US1** → **US2** → **US3** → **Polish**
- US1, US2 and US3 change different pages and could be done in any order after Foundational. Doing them in
  order avoids conflicts in `base.html`, `test_layout.py` and `test_projects_routes.py`

### Within phases

- T002 before every page. T003 before T005, T012, T014 and T015
- T004 → T005
- T006, T007 and T008 → T009 → T010; T011 and T012 can follow T009 in any order
- T013 → T014 and T015
- T017 → T018 → T019 → T020 → T021

### Parallel opportunities

- **Foundational**: T002 and T003 together
- **US2**: T007 and T008 alongside T006; T011 alongside T010 and T012
- **US3**: T015 alongside T014
- **Polish**: T016 alongside anything

## Parallel Example: User Story 2

```text
# Tests, in different files:
T006  tests/unit/test_layout.py
T007  tests/unit/test_dashboard_routes.py
T008  tests/unit/test_{projects,stories,people}_routes.py and tests/conftest.py

# Then, once the top bar exists:
T010  app/templates/dashboard/index.html
T011  app/templates/auth/login.html and app/templates/errors/
T012  app/templates/stories/show.html
```

## Implementation Strategy

- **MVP**: Phases 1–3. The project page, where people spend most of their time, has its new layout.
- **Then**: US2 adds the top bar and the landing, sign-in, story and error pages; US3 finishes the forms.
- All stories ship in one implementation pull request, as the constitution requires, so nobody sees a
  half-styled app. Commit after each phase, and compare with the mockups at each checkpoint.
