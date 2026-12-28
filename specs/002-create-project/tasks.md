---

description: "Task list for Create Project"
---

# Tasks: Create Project

**Input**: Design documents from `/specs/002-create-project/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. Constitution Principle IV (NON-NEGOTIABLE) requires automated tests and at least
75% unit-test coverage. Within each story, write the tests first and make sure they fail before
implementing, except where a task says otherwise.

**Organization**: Tasks are grouped by user story. Two placements are deliberate:

- The project page is built in **US1**, because creating a project ends on that page. US2 adds the
  list and proves the page is private.
- The role guards and the owner check are built in **US1**, so no version of the code lets the wrong
  person create or view a project. US3 proves the role rules and finishes what other users see.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: The user story the task belongs to (US1, US2, US3)
- Paths are relative to the repository root. "Contract" means
  `specs/002-create-project/contracts/http-routes.md`

---

## Phase 1: Setup

**Purpose**: Start from a known-good state

- [X] T001 On `feat/002-create-project`, created from `main` after the plan pull request merges, install `requirements-dev.txt` in a Python 3.12 virtual environment and run `pytest` to confirm the feature 001 tests pass before any change. No new dependencies are added (research R11)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The table, model, messages, test helpers and shared form handling that every story needs

**⚠️ CRITICAL**: No user-story work can begin until this phase is complete

### Tests (write first; they must fail)

- [X] T002 [P] Add project cases to `tests/unit/test_models.py`: saving a valid project works; the database rejects values that break data-model.md `Project.owner_user_id` (missing owner; deleting a user who owns a project), `Project.name` (empty) and `Project.sprint_length_weeks` (0, 53, NULL); the same data-model.md `Project.name_key` is rejected for one owner and accepted for two. The existing drift check covers the new table automatically
- [X] T003 [P] Write `tests/unit/test_csrf.py` using `csrf_app` and freezegun for all three rows of the Contract's "Changes to feature 001 behavior", using the existing `/roles/grant` form: a form submitted two hours after opening with a valid session is accepted; a POST with no session redirects to `/login` with `session_expired`; a POST with a valid session and no token returns 400. Also check that a POST whose session passed 7 days while its cookie is still present redirects to `/login` with `session_expired`
- [X] T004 [P] Add a case to `tests/unit/test_config.py`: `load_config` sets `WTF_CSRF_TIME_LIMIT` to `None`

### Implementation

- [X] T005 Create `app/models/project.py` with the `Project` model: data-model.md `Project.id`, `Project.owner_user_id`, `Project.name`, `Project.name_key`, `Project.description`, `Project.sprint_length_weeks` and `Project.created_at`, the three named constraints in data-model.md "Table constraints", and an `owner` relationship to `User`. Export `Project` from `app/models/__init__.py`
- [X] T006 Create `migrations/versions/0002_create_projects.py` (`down_revision = "0001"`), matching the T005 model exactly for data-model.md `Project.owner_user_id`, `Project.name`, `Project.name_key`, `Project.description`, `Project.sprint_length_weeks` and `Project.created_at`; `downgrade` drops the table. Do not edit revision `0001`. T002 and the drift check must pass
- [X] T007 [P] Set `WTF_CSRF_TIME_LIMIT = None` in both `load_config` and `TestConfig` in `app/config.py` (research R4)
- [X] T008 Change the `CSRFError` handler in `app/__init__.py`: when `validate_session()` is not `VALID`, call `end_session()`, flash `session_expired` and redirect to `auth.login`; otherwise keep the 400 page. Keep the existing log line (research R4). T003 must pass once T007 is also done
- [X] T009 [P] Add the message keys from the Contract to `app/messages.py`: `project_created`, `project_save_failed`, `project_name_required`, `project_name_too_long`, `project_name_taken`, `project_description_too_long` and `project_sprint_length_invalid`. Each field message says how to fix the problem and states the limit where there is one
- [X] T010 Add a `make_project(owner, name=..., description=None, sprint_length_weeks=2, created_at=None)` fixture to `tests/conftest.py` that inserts a `Project` directly (after T005)

**Checkpoint**: `pytest` passes, the migration upgrades and downgrades, and existing forms handle
expired sessions properly

---

## Phase 3: User Story 1 - Create a Project (Priority: P1) 🎯 MVP

**Goal**: A Project Lead opens the form from the landing page, creates a project, and lands on its
page.

**Independent Test**: Log in as a Project Lead, submit a valid name and sprint length, and check that
the project is saved, its page is shown with a success message, and it can still be opened after
logging out and back in. Manually: quickstart.md scenarios 2, 3, 4, 6–10 and 17.

### Tests for User Story 1 ⚠️ (write first; they must fail)

- [X] T011 [P] [US1] Write `tests/unit/test_project_service.py` for `create_project`: a valid project is saved with trimmed values and the given owner; an empty description is stored as NULL; every rule in data-model.md "Validation rules" is checked at its limits (names of 100 and 101 characters; descriptions of 1,000 and 1,001, including one with `\r\n` line breaks; sprint lengths `1`, `52`, `0`, `53`, `-1`, `1.5`, `1_0`, `+2`, `abc`, a non-Latin digit and empty); several bad fields return all their errors together; the same name in different letter case or with outer spaces returns `project_name_taken` and `existing_project_id`; another owner may use the same name; a duplicate that appears between the check and the insert (simulated) returns `project_name_taken` and leaves one project; any other database error returns `FAILED`, saves nothing and logs `project_create_failed` without the name or description
- [X] T012 [P] [US1] Write `tests/unit/test_projects_routes.py` (US1 cases) as a Project Lead: `GET /projects/new` shows the three fields with sprint length empty, a CSRF token, and no mention of GitHub; each `POST /projects` row in the Contract for a valid session gives the stated status, message and data change; a rejected form keeps exactly what was typed and links each error to its field (`aria-invalid`, `aria-describedby`); a taken name shows a link to the existing project; an extra `owner_user_id` form field is ignored; posting the same form twice leaves one project; `GET /projects/<id>` as the owner shows every item in the Contract, with the creation date in UTC; `<b>` in a name or description is escaped; the invite button is disabled and is not inside a form
- [X] T013 [P] [US1] Add a case to `tests/unit/test_dashboard_routes.py`: a Project Lead sees a "Create project" link to `/projects/new`

### Implementation for User Story 1

- [X] T014 [US1] Create `app/services/project_service.py` with `CreateStatus`, `CreateResult` and `create_project(owner_id, name, description, sprint_length)`, following data-model.md "Service interface" and "State flow". Clean and check data-model.md `Project.name`, `Project.description` and `Project.sprint_length_weeks`, and compute data-model.md `Project.name_key`, as in research R2 and R5. On a database error, roll back and decide between a duplicate name and `FAILED` as in research R3. Log the two events in the Contract's "Logging" table
- [X] T015 [US1] Add `get_visible_project(user_id, project_id)` to `app/services/project_service.py` (after T014, same file): one query that matches both the ID and data-model.md `Project.owner_user_id`, loading the owner with it; returns `None` otherwise (research R6)
- [X] T016 [US1] Create the `projects` Blueprint in `app/projects/__init__.py` (`url_prefix="/projects"`) and `app/projects/routes.py` with `GET /projects/new`, `POST /projects` and `GET /projects/<int(max=2147483647):project_id>`, as in the Contract. Put `@login_required` on all three and `@role_required(PROJECT_LEAD)` on the first two. Routes only read input, call the service, and render or redirect; `None` from `get_visible_project` becomes a 404. Register the Blueprint in `app/__init__.py` (after T008, same file) and add `"projects"` to `BLUEPRINTS` in `tests/unit/test_architecture.py`. Make sure `POST /projects` works without a trailing slash or redirect
- [X] T017 [P] [US1] Create `app/templates/projects/new.html` with the fields and hints in the Contract, inline errors, the link to an existing project when the name is taken, and no `maxlength` attributes (research R5). Add styles for hints and field errors to `app/templates/base.html`
- [X] T018 [P] [US1] Create `app/templates/projects/show.html` with the details in the Contract: line breaks kept in the description, the UTC-labeled creation date (research R10), the disabled "Invite people" button labeled as not available yet, and a link back to `/`
- [X] T019 [US1] Add a "Your projects" section with a "Create project" link, shown only to Project Leads, to `app/templates/dashboard/index.html`

**Checkpoint**: T011–T013 pass. A Project Lead can create a project and see its page. This is the MVP

---

## Phase 4: User Story 2 - Find and Open My Projects (Priority: P2)

**Goal**: Owners see all their projects on the landing page and can open each one; nobody else can.

**Independent Test**: Insert two projects for one user and one for another. The first user sees only
their two, newest first, and gets the same not-found page for the other user's project as for one that
doesn't exist. Manually: quickstart.md scenarios 1, 5, 11 and 14.

### Tests for User Story 2 ⚠️ (write first)

- [X] T020 [P] [US2] Add `list_owned_projects` and `get_visible_project` cases to `tests/unit/test_project_service.py`: only the user's own projects are returned, newest first, with the higher ID first when times are equal; an empty list for a user with none; `get_visible_project` returns the owner's project and `None` for someone else's or a missing one. The `get_visible_project` cases should pass already, because T015 builds it; the `list_owned_projects` cases must fail before T023
- [X] T021 [P] [US2] Add privacy cases to `tests/unit/test_projects_routes.py`: another user's project and a missing project return 404 with identical page bodies, including when the viewer is an Administrator or another Project Lead; IDs `abc` and `2147483648` return 404; an owner who no longer holds `lead` can still open their project page. These should pass already, because T015 and T016 build the check in; confirm they fail if the owner condition is temporarily removed
- [X] T022 [P] [US2] Add cases to `tests/unit/test_dashboard_routes.py`: a Project Lead's projects are listed newest first, each linking to its page, with "Create project" still shown; a Project Lead with none sees "You don't have any projects yet." and the link; an owner who no longer holds `lead` still sees their projects but no "Create project" link; other people's projects never appear; names are escaped; a project created through the form is still listed after logging out and back in (FR-012, SC-002). The list and empty-message cases must fail before T024; checks that something is absent may pass already

### Implementation for User Story 2

- [X] T023 [US2] Add `list_owned_projects(user_id)` to `app/services/project_service.py`, filtered by data-model.md `Project.owner_user_id` and ordered by data-model.md `Project.created_at` then `Project.id`, both descending (research R9)
- [X] T024 [US2] Pass the current user's projects to the page in `app/dashboard/routes.py`, and in `app/templates/dashboard/index.html` show the section to everyone who owns a project and add the list and the Project Lead empty message from the Contract's dashboard table

**Checkpoint**: US1 and US2 both work. Owners can find their projects again

---

## Phase 5: User Story 3 - Limit Who Can Create Projects (Priority: P2)

**Goal**: Only Project Leads can create projects, and everyone else sees a clear landing page.

**Independent Test**: As a Developer, and as an Administrator without Project Lead, check that there
is no create link, that the form is denied, and that a direct submission creates nothing. Manually:
quickstart.md scenarios 12, 13, 15 and 16.

### Tests for User Story 3 ⚠️ (write first)

- [ ] T025 [P] [US3] Add access cases to `tests/unit/test_projects_routes.py`: a Developer, and an Administrator without `lead`, get 403 from `GET /projects/new` and `POST /projects`, and no project is saved; someone granted `lead` after logging in still gets 403 until their next login; a visitor who isn't logged in is redirected to `/login` from the form and from a project page; a POST after the 7-day session ends saves nothing and shows `session_expired`; with `csrf_app`, a Project Lead's POST without a token returns 400 and saves nothing. These should pass already, because T016 builds the guards in; confirm the 403 cases fail if `@role_required` is temporarily removed
- [ ] T026 [P] [US3] Add cases to `tests/unit/test_dashboard_routes.py`: a Developer, and an Administrator without `lead`, who own no projects see "You're not on any projects yet." and no "Create project" link. The message cases must fail before T027; the missing-link checks should pass already, because T019 shows the link only to Project Leads

### Implementation for User Story 3

- [ ] T027 [US3] In `app/templates/dashboard/index.html`, show the "Your projects" section to every user, with "You're not on any projects yet." for users without `lead` who own none (FR-009). Now that the page covers more than roles, change its browser title to "Home · Sprint Board" and the "Back to your roles" link in `app/templates/roles/grant.html` to "Back to Sprint Board". The feature 001 dashboard tests must still pass

**Checkpoint**: All three stories work

---

## Phase 6: Polish & Cross-Cutting Concerns

- [ ] T028 [P] Extend `tests/integration/test_postgres_schema.py` with the data-model.md "Table constraints" on real Postgres: the unique owner and data-model.md `Project.name_key` pair, the checks on data-model.md `Project.name` and `Project.sprint_length_weeks`, and the delete rule on data-model.md `Project.owner_user_id`. Run it with `TEST_DATABASE_URL` pointing at a disposable database, never the development one, because it drops every table
- [ ] T029 [P] Update the CSRF rows in `specs/001-user-login/contracts/http-routes.md` (`POST /logout`, `POST /roles/grant` and "Errors") to match the Contract's "Changes to feature 001 behavior", linking to it. Mention this correction in the pull request description
- [ ] T030 Run `pytest` and confirm that every test passes and total coverage is **at least 75%**; add focused tests in `tests/unit/` for any uncovered service branch
- [ ] T031 Apply the migration to the development database with `flask --app app db upgrade`, run the manual scenarios in `specs/002-create-project/quickstart.md`, and record any differences as follow-up tasks in `specs/002-create-project/tasks.md`. Time scenario 3 for SC-001, and check that the landing page loads in under 1 second for a user with about 50 projects (plan.md Performance Goals)
- [ ] T032 Run the "Pre-merge checks" in `specs/002-create-project/quickstart.md`, confirm no `.env` file or secret is staged, and open the implementation pull request from `feat/002-create-project`: link `specs/002-create-project/spec.md`, state that it is the implementation phase, report test results and coverage, note that migration `0002` must be applied to each environment's database before the new code is deployed there, and merge with a merge commit after review

---

## Dependencies & Execution Order

### Phases

- **Setup** → **Foundational** → **US1** → **US2** → **US3** → **Polish**
- **US2** needs US1's service and project page. **US3** needs US1's routes and US2's dashboard section.
  Because the stories share `project_service.py`, `index.html` and the test files, run them in order
  rather than side by side

### Within phases

- T005 → T006 → T010; T007 and T008 together make T003 pass
- T014 → T015 (same file) → T016; T017 and T018 can be written alongside, using the Contract
- T008 → T016 (both edit `app/__init__.py`)
- T019 → T024 → T027 (all edit `app/templates/dashboard/index.html`)
- T030 → T031 → T032

### Parallel opportunities

- **Foundational**: T002, T003 and T004 together; then T007 and T009 alongside T005
- **US1**: T011, T012 and T013 together; T017 and T018 together
- **US2**: T020, T021 and T022 together
- **US3**: T025 and T026 together
- **Polish**: T028 and T029 together

## Parallel Example: User Story 1

```text
# Tests, each in its own file:
T011  tests/unit/test_project_service.py
T012  tests/unit/test_projects_routes.py
T013  tests/unit/test_dashboard_routes.py

# Then the two page templates, alongside the service and routes:
T017  app/templates/projects/new.html (and base.html)
T018  app/templates/projects/show.html
```

## Implementation Strategy

- **MVP**: Phases 1–3. A Project Lead can create a project and see its page. The access rules are
  already enforced at this point.
- **Then**: US2 makes projects easy to find again; US3 finishes the landing page for everyone else.
- All stories ship in one implementation pull request, as the constitution requires. Commit after each
  task or logical group, and stop at any checkpoint to check the story by hand.
