---

description: "Task list for Add Stories"
---

# Tasks: Add Stories

**Input**: Design documents from `/specs/003-add-stories/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. Constitution Principle IV (NON-NEGOTIABLE) requires automated tests and at least
75% unit-test coverage. Within each story, write the tests first and make sure they fail before
implementing, except where a task says otherwise.

**Organization**: Tasks are grouped by user story. Two placements are deliberate:

- The list on the project page is built in **US1**, because creating a story ends with it listed there.
  US2 adds the story page and the links to it.
- The project access check is built in with each route in **US1** and **US2**, so no version of the code
  exposes a story. US3 proves it for every kind of user.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: The user story the task belongs to (US1, US2, US3)
- Paths are relative to the repository root. "Contract" means
  `specs/003-add-stories/contracts/http-routes.md`

---

## Phase 1: Setup

**Purpose**: Start from a known-good state

- [X] T001 On `feat/003-add-stories`, created from `main` after the plan pull request merges, install `requirements-dev.txt` in a Python 3.12 virtual environment and run `pytest` to confirm the existing tests pass before any change. No new dependencies are added (research R9)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The table, model, messages and test helper that every story needs

**⚠️ CRITICAL**: No user-story work can begin until this phase is complete

### Tests (write first; they must fail)

- [X] T002 Add story cases to `tests/unit/test_models.py`: a valid story saves, with and without points, and `created_at_utc` is in UTC; the database rejects values that break data-model.md `Story.project_id` (missing; deleting a project that has stories), data-model.md `Story.creator_user_id` (missing; deleting a user who created a story), data-model.md `Story.title` (empty) and data-model.md `Story.points` (0, 4, 22); the same data-model.md `Story.form_token` is rejected twice in one project and accepted in two; two stories in a project may share a title. The existing drift check covers the new table automatically

### Implementation

- [X] T003 Create `app/models/mixins.py` with the `created_at_utc` property moved unchanged out of `app/models/project.py`, and make `Project` use it (research R8). The existing project tests must still pass
- [X] T004 Create `app/models/story.py` with the `Story` model (after T003): data-model.md `Story.id`, `Story.project_id`, `Story.creator_user_id`, `Story.title`, `Story.description`, `Story.points`, `Story.form_token` and `Story.created_at`; the three named constraints in data-model.md "Table constraints"; the allowed points in one constant; and `project` and `creator` relationships. Export `Story` from `app/models/__init__.py`
- [X] T005 Create `migrations/versions/0003_create_stories.py` (`down_revision = "0002"`), matching the T004 model exactly for data-model.md `Story.project_id`, `Story.creator_user_id`, `Story.title`, `Story.description`, `Story.points`, `Story.form_token` and `Story.created_at`, with its own copy of the allowed points (research R4); `downgrade` drops the table. Do not edit earlier revisions. T002 and the drift check must pass
- [X] T006 [P] Add the seven keys and texts in the Contract's "Messages" table to `app/messages.py`
- [X] T007 Add a `make_story(project, title=..., description=None, points=None, creator=None, created_at=None)` fixture to `tests/conftest.py` that inserts a `Story` directly with a new form token; the creator defaults to the project's owner (after T004)

**Checkpoint**: `pytest` passes and the migration upgrades and downgrades

---

## Phase 3: User Story 1 - Create a Story in a Project (Priority: P1) 🎯 MVP

**Goal**: A project's owner opens the form from the project page, adds a story, and sees it listed there.

**Independent Test**: Log in as a project's owner, submit a valid title, description and points, and
check that the story is saved and listed on the project page with a success message, and is still there
after logging out and back in. Manually: quickstart.md scenarios 2, 3, 5–11, 13 and 16.

### Tests for User Story 1 ⚠️ (write first; they must fail)

- [X] T008 [P] [US1] Write `tests/unit/test_story_service.py` for `create_story` and `list_project_stories`:
  - **Saving**: a valid story is saved with trimmed values, the given project and the given creator; an empty description and empty points are stored as NULL
  - **Validation**: every rule in data-model.md "Validation rules" is checked at its limits (titles of 200 and 201 characters; descriptions of 5,000 and 5,001, including one with `\r\n` line breaks; every allowed points value, and `0`, `4`, `22`, `-1`, `1.5`, `05`, `+5`, `abc` and a non-Latin digit); several bad fields return all their errors together
  - **Repeated forms**: the same token with the same content returns `CREATED` with the first story's ID and leaves one story; the same token with a different title, description or points returns `FORM_REUSED` and leaves the first story unchanged; both also hold when the first story appears between the check and the insert (simulated); a new token with the same content creates a second story
  - **Failures**: a project the user can't see returns `NOT_FOUND` and saves nothing, even with invalid fields; any other database error returns `FAILED`, saves nothing, and logs `story_create_failed` without the title or description
  - **Listing**: only the given project's stories are returned, newest first, with the higher ID first when times are equal, and descriptions are not loaded (research R6)
- [X] T009 [P] [US1] Write `tests/unit/test_stories_routes.py` (US1 cases) as a project's owner: the form shows the project's name, the three fields with "Not estimated" selected, exactly the allowed points, a CSRF token and a form token that differs each time it is opened; each `POST` row in the Contract for a valid session gives the stated status, message and data change; a rejected form keeps exactly what was typed, the chosen points and the same form token, and links each error to its field (`aria-invalid`, `aria-describedby`); a reused form keeps what was typed with a new token, and submitting that adds the second story; an extra `creator_user_id` or `project_id` form field is ignored; an owner who no longer holds `lead` can still add a story
- [X] T010 [P] [US1] Add cases to `tests/unit/test_projects_routes.py`: the project page has an "Add story" link; it lists its own stories newest first with "1 point", "5 points" or "Not estimated", and none from another project; `<b>` in a title is escaped; a story added through the form is still listed after logging out and back in (FR-013, SC-002); the invite placeholder is unchanged

### Implementation for User Story 1

- [X] T011 [US1] Create `app/services/story_service.py` with `CreateStatus`, `CreateResult` and `create_story(user_id, project_id, form_token, title, description, points)`, following data-model.md "Service interface" and "State flow". Check access with `get_visible_project` from `app/services/project_service.py` before anything else, with a comment that Administrator viewing will need a separate creation check (research R3). Clean and check data-model.md `Story.title`, data-model.md `Story.description` and data-model.md `Story.points` (research R4 and R5). Handle a repeated data-model.md `Story.form_token`, before the insert and after an integrity error, as in research R2. Log the two events in the Contract's "Logging" table. Expose the allowed points for the form, since routes may not import model constants
- [X] T012 [US1] Add `list_project_stories(project_id)` to `app/services/story_service.py` (after T011, same file), filtered by data-model.md `Story.project_id`, ordered by data-model.md `Story.created_at` then `Story.id`, both descending, and loading only the ID, title and points (research R6)
- [X] T013 [US1] Create the `stories` Blueprint in `app/stories/__init__.py` with the prefix `/projects/<int(max=2147483647):project_id>/stories`, and `app/stories/routes.py` with `GET /new` and `POST ""`, as in the Contract. Put `@login_required` on both and no role guard; both enforce the access rule (FR-003). Check project access before reading the form token, so a hidden project is always 404 and a bad token is 400 only for someone who can see the project. Routes only read input, call services, and render or redirect. Register the Blueprint in `app/__init__.py` and add `"stories"` to `BLUEPRINTS` in `tests/unit/test_architecture.py`
- [X] T014 [P] [US1] Create `app/templates/stories/new.html` with the fields and hints in the Contract, the hidden form token, an "Add story" button, inline errors, no `maxlength` attributes, and a link back to the project. In `app/templates/base.html`, style `select` like the other fields
- [X] T015 [US1] Pass the project's stories to its page in `app/projects/routes.py`, calling `list_project_stories` only after the access check, and add the "Stories" section above "People" in `app/templates/projects/show.html` with the "Add story" link and the list of titles and points. Titles become links in T019

**Checkpoint**: T008–T010 pass. An owner can add stories and see them listed. This is the MVP

---

## Phase 4: User Story 2 - See a Project's Stories (Priority: P2)

**Goal**: The owner can open any story from the list and see its full details.

**Independent Test**: Insert two stories in one project and one in another. Each project page lists only
its own stories, and each link opens the right story in full. Manually: quickstart.md scenarios 1, 4 and 12.

### Tests for User Story 2 ⚠️ (write first; they must fail)

- [X] T016 [P] [US2] Add cases to `tests/unit/test_stories_routes.py` and `tests/unit/test_story_service.py`: the story page shows every item in the Contract, with line breaks kept, the date in UTC and a link back to the project; an empty description is omitted and missing points show as "Not estimated"; `<b>` in the title or description is escaped; a story opened under another project the same user owns, a missing story, and the IDs `abc` and `2147483648` all return 404
- [X] T017 [P] [US2] Add cases to `tests/unit/test_projects_routes.py`: each listed title links to its own story page; a project without stories shows "There are no stories yet." and the "Add story" link

### Implementation for User Story 2

- [X] T018 [US2] Add `get_project_story(user_id, project_id, story_id)` to `app/services/story_service.py`: check access with `get_visible_project`, then one query matching both data-model.md `Story.id` and data-model.md `Story.project_id`, loading the creator and project with it. Add `GET /<int(max=2147483647):story_id>` with `@login_required` to `app/stories/routes.py`, turning `None` into a 404, and create `app/templates/stories/show.html` as in the Contract
- [X] T019 [US2] In `app/templates/projects/show.html`, link each title to its story and add the empty message (after T018, because the link needs its route)

**Checkpoint**: US1 and US2 both work. Stories can be listed and opened

---

## Phase 5: User Story 3 - Keep Stories Private to the Project (Priority: P2)

**Goal**: Only people who can see the project can reach its stories or add to them.

**Independent Test**: As a user who doesn't own the project, check that its stories and form can't be
opened and that a direct submission creates nothing. Manually: quickstart.md scenarios 14 and 15.

### Tests for User Story 3 (these should pass already)

T013 and T018 build the access check in. To prove these tests work, temporarily remove the access check
in `app/services/story_service.py` and `app/stories/routes.py`, see them fail, and restore it.

- [X] T020 [US3] Add access cases to `tests/unit/test_stories_routes.py`: for a Developer, another Project Lead and an Administrator who don't own the project, the form, a `POST` and a story page all return 404 with the same body as for a project that doesn't exist, and nothing is saved (FR-002, FR-003); the same holds for a `POST` with invalid fields or a missing form token; a visitor who isn't logged in is redirected to `/login` from the form and from a story page, and neither response contains the project's or story's text
- [X] T021 [P] [US3] Add story-form cases to `tests/unit/test_csrf.py` using `csrf_app`: a `POST` with no session, and one after the 7-day session ends, save nothing and redirect to `/login` with `session_expired`; an owner's `POST` without a CSRF token returns 400 and saves nothing

**Checkpoint**: All three stories work

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T022 [P] Extend `tests/integration/test_postgres_schema.py` on real Postgres with the data-model.md "Table constraints" and the delete rules on data-model.md `Story.project_id` and `Story.creator_user_id`; a title and description at the full lengths of data-model.md `Story.title` and data-model.md `Story.description`; and eight simultaneous `create_story` calls with one form token, which must all return `CREATED` with the same story ID and leave one story. Run it with `TEST_DATABASE_URL` pointing at a disposable database, never the development one, because it drops every table
- [X] T023 [P] In `specs/002-create-project/contracts/http-routes.md`, add a line to `GET /projects/<id>` saying the page also lists the project's stories, linking to the Contract. Mention this in the pull request description
- [X] T024 Run `pytest` and confirm that every test passes and total coverage is **at least 75%**; add focused tests in `tests/unit/` for any uncovered service branch
- [ ] T025 Apply the migration to the development database with `flask --app app db upgrade`, run the manual scenarios in `specs/003-add-stories/quickstart.md`, and record any differences as follow-up tasks in `specs/003-add-stories/tasks.md`. Time scenario 3 for SC-001, and check that the page of a project with 300 stories loads in under 1 second (plan.md Performance Goals)
- [ ] T026 Run the "Pre-merge checks" in `specs/003-add-stories/quickstart.md`, confirm no `.env` file or secret is staged, and open the implementation pull request from `feat/003-add-stories`: link `specs/003-add-stories/spec.md`, state that it is the implementation phase, report test results and coverage, note that migration `0003` must be applied to each environment's database before the new code is deployed there, and merge with a merge commit after review

---

## Dependencies & Execution Order

### Phases

- **Setup** → **Foundational** → **US1** → **US2** → **US3** → **Polish**
- **US2** needs US1's service, Blueprint and list. **US3** tests the routes from both. The stories share
  `story_service.py`, `routes.py`, `projects/show.html` and the test files, so run them in order rather
  than side by side

### Within phases

- T003 → T004 → T005 → T007; T002 passes after T005
- T011 → T012 (same file) → T013 → T015; T014 can be written alongside, using the Contract
- T018 → T019
- T024 → T025 → T026

### Parallel opportunities

- **Foundational**: T006 alongside any other task
- **US1**: T008, T009 and T010 together; T014 alongside T011–T013
- **US2**: T016 and T017 together
- **US3**: T020 and T021 together
- **Polish**: T022 and T023 together

## Parallel Example: User Story 1

```text
# Tests, each in its own file:
T008  tests/unit/test_story_service.py
T009  tests/unit/test_stories_routes.py
T010  tests/unit/test_projects_routes.py

# Then the form template, alongside the service:
T011  app/services/story_service.py
T014  app/templates/stories/new.html (and base.html)
```

## Implementation Strategy

- **MVP**: Phases 1–3. An owner can add stories and see them listed, and the access rules are already
  enforced.
- **Then**: US2 adds the story page; US3 proves that nobody else can reach any of it.
- All stories ship in one implementation pull request, as the constitution requires. Commit after each
  task or logical group, and stop at any checkpoint to check the story by hand.
