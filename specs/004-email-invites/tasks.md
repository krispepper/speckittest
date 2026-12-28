---

description: "Task list for Email Invites"
---

# Tasks: Email Invites

**Input**: Design documents from `/specs/004-email-invites/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Included. Constitution Principle IV (NON-NEGOTIABLE) requires automated tests and at least
75% unit-test coverage. Within each story, write the tests first and make sure they fail before
implementing, except where a task says otherwise. No automated test may contact Google.

**Organization**: Tasks are grouped by user story. Two placements are deliberate:

- Developer access to a project is built in **Foundational**, because US1 must tell a developer (403)
  from a stranger (404), and US2 ends on the project page.
- The owner-only parts of the project page are built that way in **US1**, so no version of the code shows
  invited addresses to developers. US3 proves it.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: The user story the task belongs to (US1 to US4)
- Paths are relative to the repository root. "Routes contract" means
  `specs/004-email-invites/contracts/http-routes.md`; "Email contract" means
  `specs/004-email-invites/contracts/email.md`

---

## Phase 1: Setup

**Purpose**: Start from a known-good state

- [X] T001 On `feat/004-email-invites`, created from `main` after the plan pull request merges, install `requirements-dev.txt` in a Python 3.12 virtual environment and run `pytest` to confirm the existing tests pass before any change. No new dependencies are added (research R2)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Tables, address checks, settings, messages, test helpers and developer access

**⚠️ CRITICAL**: No user-story work can begin until this phase is complete

### Tests (write first; they must fail)

- [X] T002 [P] Add cases to `tests/unit/test_models.py`: a valid member, invitation and email record save; the database rejects a second row for the same data-model.md `ProjectMember.project_id` and data-model.md `ProjectMember.user_id`, a second row for the same data-model.md `ProjectInvitation.project_id` and data-model.md `ProjectInvitation.email`, and any missing required field; deleting a project or a member's user deletes their rows, and deleting a user who added or invited someone is refused (research R11). The existing drift check covers the new tables automatically
- [X] T003 [P] Write `tests/unit/test_email_address.py`: trimming and lowercasing; ordinary addresses are accepted, including one of 320 characters; `a,b@x.com`, `a;b@x.com`, `<a@x.com>`, quotes, brackets, spaces, line breaks, a null character, non-ASCII characters, two `@`, a missing part and 321 characters are rejected (research R3). Add a case to `tests/unit/test_roles_routes.py`: granting to `a,b@x.com` shows `grant_invalid_email`
- [X] T004 [P] Add cases to `tests/unit/test_config.py`: the five settings in the Email contract are read and trimmed, a trailing slash is removed from `APP_BASE_URL`, and the app starts when any or all are missing (research R10)
- [X] T005 [P] Add cases to `tests/unit/test_project_service.py`: `get_visible_project` returns the project for a developer on it, and `None` for a developer on another project, an Administrator, and someone with only a pending invitation

### Implementation

- [X] T006 Create `app/models/membership.py` with three models, and export them from `app/models/__init__.py`:
  - `ProjectMember`: data-model.md `ProjectMember.project_id`, data-model.md `ProjectMember.user_id`, data-model.md `ProjectMember.added_by_user_id` and data-model.md `ProjectMember.added_at`
  - `ProjectInvitation`: data-model.md `ProjectInvitation.id`, data-model.md `ProjectInvitation.project_id`, data-model.md `ProjectInvitation.email`, data-model.md `ProjectInvitation.invited_by_user_id` and data-model.md `ProjectInvitation.created_at`, with its unique constraint
  - `InvitationEmail`: data-model.md `InvitationEmail.id`, data-model.md `InvitationEmail.project_id`, data-model.md `InvitationEmail.sender_user_id`, data-model.md `InvitationEmail.email` and data-model.md `InvitationEmail.claimed_at`
- [X] T007 Create `migrations/versions/0004_create_project_people.py` (`down_revision = "0003"`), matching the T006 models exactly, including every index, delete rule and constraint in `specs/004-email-invites/data-model.md`; `downgrade` drops the three tables. Do not edit earlier revisions. T002 and the drift check must pass
- [X] T008 [P] Create `app/services/email_address.py` with `normalize_email` and `is_valid_email`, moved out of `app/services/role_service.py` and tightened as in research R3; make `role_service` use it. The existing grant tests must still pass
- [X] T009 [P] Read the five settings in the Email contract in `load_config` in `app/config.py`, add empty values to `TestConfig`, and add them with comments and no real values to `.env.example`
- [X] T010 [P] Add the fifteen keys and texts in the Routes contract's "Messages" table to `app/messages.py`
- [X] T011 Widen `get_visible_project` in `app/services/project_service.py` to the owner or a developer on the project (research R7), and update the comments there and in `app/services/story_service.py`. Administrator viewing stays out of scope, so the note that it needs a separate creation check remains (after T006)
- [X] T012 Add to `tests/conftest.py`: `make_member(project, user)` and `make_invitation(project, email, created_at=None)`; and `fake_gmail`, which fills in the email settings, replaces the HTTP calls in `app/services/mail_service.py`, records each message, and can be told to refuse the token, return an error, fail to connect or time out. Import `mail_service` only when the fixture is used, because T017 creates it later. Block connections to anything but the local machine in every unit test (after T006)

**Checkpoint**: `pytest` passes, the migration upgrades and downgrades, and a developer inserted by hand
can open a project and its stories

---

## Phase 3: User Story 1 - Invite a Developer by Email (Priority: P1) 🎯 MVP

**Goal**: An owner invites someone from the project page. They are added or left pending, and emailed.

**Independent Test**: As an owner, invite one person with an account and one without. Both get an email;
the first is listed as a developer and the second as pending. Manually: quickstart.md scenarios 1–6, 14
and 15.

### Tests for User Story 1 ⚠️ (write first; they must fail)

- [X] T013 [P] [US1] Write `tests/unit/test_mail_service.py` using `fake_gmail`: both requests match the Email contract's "Calls to Google"; the message has one recipient, the right sender, and text that survives non-ASCII names; every row of the outcome table gives `SENT`, `FAILED` or `UNKNOWN`; each missing setting gives `FAILED` without any request and logs only its name; `invalid_grant` logs `reason=reauthorize`; no log contains an address, name, token, secret or message text
- [X] T014 [P] [US1] Write `tests/unit/test_people_service.py` for `invite`, `resend`, `list_developers` and `list_pending`:
  - **Adding**: an address with an account, in any letter case and with outer spaces, becomes a member at once, and any pending invitation for it is deleted; an address without one becomes a single pending invitation
  - **Rejecting**: every "invite" row in data-model.md "Rules" returns its error, saves nothing and sends nothing; a developer gets `FORBIDDEN` and a stranger `NOT_FOUND`
  - **Email text**: both messages match the Email contract; the link uses `APP_BASE_URL`; line breaks in names become spaces; `<b>` is left as typed
  - **Limits**, with freezegun: a second email for the same project and address is refused at 59 seconds and allowed at 60, including after the invitation was deleted and made again; another project or address is not affected; the 50th email in 24 hours is sent and the 51st is not, across all the owner's projects; records older than 24 hours are deleted
  - **Failures**: when sending fails the person is still added or pending, the result is `NOT_SENT`, and a retry is allowed at once; after an unclear answer the result is `NOT_SENT` and a retry must wait; the data is committed before Google is called; a database error returns `FAILED`, saves nothing and sends nothing
  - **Resending**: keeps one invitation; returns `GONE` for a missing invitation or one from another project; adds the person if they now have an account
- [X] T015 [P] [US1] Write `tests/unit/test_people_routes.py` (US1 cases): each condition for `POST /projects/<id>/invitations` and `.../send` in the Routes contract gives the stated status, message and data change, including every "Email result" row; a rejected address is kept in the form and linked to its error; a developer gets 403 and a stranger 404 with the same body as a missing project; extra form fields are ignored
- [X] T016 [P] [US1] In `tests/unit/test_projects_routes.py`, replace the invite placeholder test with the owner's rows of the Routes contract's "People section": the form, developers with their emails, pending invitations with "Send again", nothing pending shown when there are none, "No developers yet.", and escaped names

### Implementation for User Story 1

- [X] T017 [P] [US1] Create `app/services/mail_service.py` with `send(to, subject, text)` as in the Email contract and research R2 and R3: a timeout of 2 seconds to connect and 3 to answer per request, no retries, no stored access token, and logging without private values
- [X] T018 [US1] Create `app/services/people_service.py` with `invite`, `resend`, `list_developers` and `list_pending`, following data-model.md "Rules", "Service interfaces" and "State flows". Use the save, send, release order and the owner's row lock in research R4, writing data-model.md `InvitationEmail.claimed_at` before sending. Compose both messages from the Email contract (after T017)
- [X] T019 [US1] Create `app/services/project_page_service.py` with `load(user_id, project_id)`, returning pending invitations and developers' emails only for the owner (research R8), and use it in `app/projects/routes.py` (after T018)
- [X] T020 [US1] Create the `people` Blueprint in `app/people/__init__.py` with the prefix `/projects/<int(max=2147483647):project_id>`, and `app/people/routes.py` with the invite and send-again routes from the Routes contract. Register it in `app/__init__.py` and add `"people"` to `BLUEPRINTS` in `tests/unit/test_architecture.py` (after T019)
- [X] T021 [US1] Replace the invite placeholder in `app/templates/projects/show.html` with the People section from the Routes contract, without the Cancel and Remove buttons, which T034 adds. Each button names its person or address for screen readers. Add any styles to `app/templates/base.html` (after T020)
- [X] T022 [P] [US1] Add `scripts/authorize_invite_email.py` as described in the Email contract. It was written and used successfully while planning (research R1). Add `tests/unit/test_authorize_script.py` with a fake Google: a wrong `state`, a refusal and a missing permission save nothing, and a success writes a file only its owner can read

**Checkpoint**: T013–T016 pass. An owner can invite people, and those with an account can already use the
project. This is the MVP

---

## Phase 4: User Story 2 - Join a Project from an Invitation (Priority: P1)

**Goal**: Someone without an account goes from the email to the project.

**Independent Test**: Invite an address that has never signed in, open the link logged out, sign in with
that address, and see the project. Manually: quickstart.md scenarios 7 and 8.

### Tests for User Story 2 ⚠️ (write first; they must fail)

- [X] T023 [P] [US2] Add cases to `tests/unit/test_auth_service.py`: a first login accepts every pending invitation for that address, adds the Developer role and deletes the invitations; so does a later login, including after a Google address change; other addresses' invitations are untouched; an invitation to a project the person owns or is on is deleted without a duplicate; an unverified email accepts nothing; a database error while accepting fails the login and changes nothing
- [X] T024 [P] [US2] Add cases to `tests/unit/test_auth_routes.py` and `tests/unit/test_guards.py`: opening a project page logged out, or with an expired session, then logging in goes to that project; it is used once; a cancelled or failed login keeps it; logging out forgets it; opening any other page, or sending a `POST`, still leads to `/`; someone who signs in with a different address gets the standard 404

### Implementation for User Story 2

- [X] T025 [US2] Add `accept_invitations(user)` to `app/services/people_service.py` as in research R5, deleting by data-model.md `ProjectInvitation.email` and never committing, and call it inside the transaction in `complete_login` in `app/services/auth_service.py`
- [X] T026 [US2] Remember the project's ID for `projects.show` in `login_required` in `app/guards.py`, with helpers in `app/services/session_service.py`; keep it through a failed login and use it once after a successful one in `app/auth/routes.py` (research R6)

**Checkpoint**: US1 and US2 both work. Anyone with a Google account can be invited and join

---

## Phase 5: User Story 3 - Work on a Project as a Developer (Priority: P1)

**Goal**: Developers find their projects and take part, without seeing what is only for the owner.

**Independent Test**: Add a developer to one of two projects. They see only that one, can open its stories
and add one, and see no invite form or addresses. Manually: quickstart.md scenarios 9 and 12.

### Tests for User Story 3 ⚠️ (write first)

- [X] T027 [P] [US3] Add cases to `tests/unit/test_dashboard_routes.py` and `tests/unit/test_project_service.py` for `list_visible_projects`: owned and joined projects are listed together, newest first, each once; other projects never appear; a developer on none still sees "You're not on any projects yet."; a Project Lead who has only joined projects sees them and "Create project". The joined-project cases must fail before T029
- [X] T028 [P] [US3] Add cases to `tests/unit/test_projects_routes.py` and `tests/unit/test_stories_routes.py` as a developer on the project: the project page shows its details, stories and developers' names, but no form, button, pending invitation or email address; stories can be opened and added, with the developer as creator, and the owner sees them; a developer on another project gets the standard 404 everywhere. These should pass already, because T011, T019 and T021 build the rules in; confirm the privacy case fails if the owner check in `app/services/project_page_service.py` is temporarily removed

### Implementation for User Story 3

- [X] T029 [US3] Replace `list_owned_projects` with `list_visible_projects(user_id)` in `app/services/project_service.py`, sharing one condition with `get_visible_project`, and use it in `app/dashboard/routes.py` (research R7)

**Checkpoint**: Developers can find and work on their projects

---

## Phase 6: User Story 4 - Undo an Invitation (Priority: P2)

**Goal**: Owners cancel pending invitations and remove developers.

**Independent Test**: Cancel an invitation and check that signing in with that address gives no access.
Remove a developer and check that they lose access while their stories stay. Manually: quickstart.md
scenarios 10, 11 and 13.

### Tests for User Story 4 ⚠️ (write first; they must fail)

- [X] T030 [P] [US4] Add cases to `tests/unit/test_people_service.py` for `cancel` and `remove`: each returns its success once and `GONE` the second time; an invitation from another project or already accepted returns `GONE` and the member stays; a cancelled address gets no access at login; a removed developer can't see the project, and their stories are unchanged; both people can be invited again; removing the owner returns `GONE`; a developer gets `FORBIDDEN`, even for themselves, and a stranger `NOT_FOUND`; a database error returns `FAILED` and changes nothing
- [X] T031 [P] [US4] Add cases to `tests/unit/test_people_routes.py` for the cancel and remove routes: every status and message in the Routes contract, including `people_change_failed`, 403 and 404; a removed developer gets the standard 404 on their next page load and when submitting a story form they already had open
- [X] T032 [P] [US4] Add cases to `tests/unit/test_projects_routes.py`: the owner sees a "Cancel" button for each pending invitation and a "Remove" button for each developer, each naming its person or address; developers see neither

### Implementation for User Story 4

- [X] T033 [US4] Add `cancel` and `remove` to `app/services/people_service.py`, each as one conditional delete so that competing requests can't both succeed, matching data-model.md `ProjectInvitation.id` or data-model.md `ProjectMember.user_id` together with the project
- [X] T034 [US4] Add the cancel and remove routes to `app/people/routes.py`, and their buttons, each a small form with a CSRF token, to `app/templates/projects/show.html` (after T033)

**Checkpoint**: All four stories work

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T035 [P] Extend `tests/integration/test_postgres_schema.py` on real Postgres, with sending faked: the unique constraints and delete rules in `specs/004-email-invites/data-model.md`; 8 simultaneous invitations of one address give one invitation and one email; with 49 emails already sent, 8 simultaneous invitations of different addresses save all 8 and send one; a cancellation and a login at the same moment never both succeed. Run it with `TEST_DATABASE_URL` pointing at a disposable database, never the development one, because it drops every table
- [X] T036 [P] Add cases to `tests/unit/test_csrf.py` for all four `people` routes: without a valid session they change nothing and redirect to `/login` with `session_expired`; without a CSRF token they return 400 and change nothing
- [X] T037 [P] Update the earlier contracts to match the Routes contract's "Changes to earlier features", linking to it: `specs/001-user-login/contracts/http-routes.md`, `specs/001-user-login/contracts/environment.md` (the five settings), `specs/002-create-project/contracts/http-routes.md` and `specs/003-add-stories/contracts/http-routes.md`. Add a note to FR-006 in `specs/001-user-login/spec.md` that someone who logs in from a project link goes to that project instead of the landing page (004 FR-010). Mention these changes in the pull request description
- [X] T038 Run `pytest` and confirm that every test passes and total coverage is **at least 75%**; add focused tests in `tests/unit/` for any uncovered service branch
- [ ] T039 Back up the development database and apply the migration with `flask --app app db upgrade`, add the email settings to the development `.env`, run the manual scenarios in `specs/004-email-invites/quickstart.md` with real email, and record any differences as follow-up tasks in `specs/004-email-invites/tasks.md`. Check whether an email to another person's inbox lands in spam. Time scenario 2 for SC-001, scenario 3 for SC-002 and scenario 8 for SC-003
- [X] T041 (added during implementation, FR-015) Welcome developers with a pop-up the first time they open a project, and list people under a "Developers" heading: data-model.md `ProjectMember.welcomed_at` in `app/models/membership.py` and `migrations/versions/0005_add_member_welcome.py`, `welcome` in `app/services/people_service.py`, `app/projects/routes.py` and `app/templates/projects/show.html`, with tests in `tests/unit/test_projects_routes.py` and `tests/unit/test_auth_routes.py`
- [ ] T040 Run the "Pre-merge checks" in `specs/004-email-invites/quickstart.md`, confirm that no `.env` file, client JSON file, token or address is staged, and open the implementation pull request from `feat/004-email-invites`: link `specs/004-email-invites/spec.md`, state that it is the implementation phase, report test results and coverage, list the five settings, note that migrations `0004` and `0005` must be applied to each environment's database before the new code is deployed there because sign-in depends on it, and merge with a merge commit after review

---

## Dependencies & Execution Order

### Phases

- **Setup** → **Foundational** → **US1** → **US2** → **US3** → **US4** → **Polish**
- After Foundational, **US3** depends only on US1's project page. **US2** and **US4** need US1's
  `people_service`. The stories share that service, `projects/show.html` and the test files, so run them
  in order rather than side by side

### Within phases

- T006 → T007; T006 → T011 and T012. T008, T009 and T010 don't depend on them
- T017 → T018 → T019 → T020 → T021
- T025 and T026 edit different files, but US2 works only with both
- T033 → T034
- T038 → T039 → T040

### Parallel opportunities

- **Foundational**: T002–T005 together; then T008, T009 and T010 alongside T006
- **US1**: T013–T016 together; T022 alongside anything
- **US2**: T023 and T024 together
- **US3**: T027 and T028 together
- **US4**: T030, T031 and T032 together
- **Polish**: T035, T036 and T037 together

## Parallel Example: User Story 1

```text
# Tests, each in its own file:
T013  tests/unit/test_mail_service.py
T014  tests/unit/test_people_service.py
T015  tests/unit/test_people_routes.py
T016  tests/unit/test_projects_routes.py

# Then, alongside each other:
T017  app/services/mail_service.py
T022  scripts/authorize_invite_email.py
```

## Implementation Strategy

- **MVP**: Phases 1–3. An owner can invite people, and those who already have an account can use the
  project.
- **Then**: US2 lets new people join, US3 lists projects for developers and proves what they can't see,
  and US4 makes mistakes fixable.
- All stories ship in one implementation pull request, as the constitution requires. Commit after each
  task or logical group, and stop at any checkpoint to check the story by hand.
