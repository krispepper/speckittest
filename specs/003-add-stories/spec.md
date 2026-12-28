# Feature Specification: Add Stories

**Feature Branch**: `003-add-stories`

**Created**: 2026-12-28

**Status**: Draft

**Input**: User description: "add stories, within a project any devloper added to the project should be able to create stories, stories should be able to have points , a title and description. Later features will include linking to git and tasks"

## Clarifications

### Session 2026-12-28

- Q: How does a developer get onto a project? → A: Left to a later feature, which will include email invitations. This feature covers only stories, so for now the project's owner is the only person who can reach a project and create stories in it.
- Q: Can the Project Lead who owns the project also create stories? → A: Yes. The intended rule is that the owner and any developer on the project can; only the owner's access is built in this feature.
- Q: Which point values are allowed? → A: A fixed list: 1, 2, 3, 5, 8, 13, 21.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Create a Story in a Project (Priority: P1)

As someone working on a project, I want to create a story with a title, a description, and points so that the team has a shared record of the work to be done.

**Why this priority**: Stories are the unit of work that Sprint Board exists to organize. Sprints, boards, and progress tracking all depend on them.

**Independent Test**: Can be tested by logging in as a project's owner, submitting the story form with a valid title, description, and points, and verifying that the story appears in that project and is still there after logging out and back in.

**Acceptance Scenarios**:

1. **Given** a project's owner, **When** they submit the story form with a valid title, description, and points, **Then** the story is saved in that project with them recorded as its creator, and they are returned to the project page with a confirmation message and the new story listed.
2. **Given** a project's owner, **When** they submit a valid title and leave the description and points empty, **Then** the story is created and shown as not estimated.
3. **Given** a project's owner filling in the form, **When** they submit an empty or too long title, a too long description, or invalid points, **Then** no story is created, the form explains what to fix next to each field, and everything they typed is kept.

---

### User Story 2 - See a Project's Stories (Priority: P2)

As someone on a project, I want to see its stories and open any of them so that I know what work the team has written down.

**Why this priority**: A story has little value if the team cannot find it again, but creation has to exist first.

**Independent Test**: Can be tested by creating two stories in one project and one in another, then verifying that each project page lists only its own stories and that each story opens to its full details.

**Acceptance Scenarios**:

1. **Given** a project with stories, **When** its owner opens the project page, **Then** every story in that project is listed, newest first, with its title and points, and each entry opens that story.
2. **Given** a project with no stories, **When** its owner opens the project page, **Then** they see a message that there are no stories yet.
3. **Given** a project's owner, **When** they open one of its stories, **Then** they see its title, description, points, creator, creation date, and the project it belongs to.

---

### User Story 3 - Keep Stories Private to the Project (Priority: P2)

As a project owner, I want stories to be reachable only by people with access to the project so that our plans stay with the team.

**Why this priority**: Stories hold a project's plans, so they must be at least as private as the project itself. The rule depends on stories existing.

**Independent Test**: Can be tested by logging in as a user who does not own the project and verifying that its stories and story form cannot be opened and that a direct submission creates nothing.

**Acceptance Scenarios**:

1. **Given** a logged-in user who does not own a project, **When** they open one of its stories or its story form directly, or submit a story some other way, **Then** they see the same "not found" message as for a project that does not exist, and no story is created.
2. **Given** a visitor who is not logged in, **When** they try to open a story or the story form, **Then** they are directed to log in and no project or story data is shown.

---

### Edge Cases

- **Title with only spaces**: Treated as empty and rejected.
- **Same title twice**: Allowed. Two stories in a project can share a title.
- **Points left empty versus zero**: Empty means not estimated and is shown that way, never as zero.
- **Double submission**: If the same form is submitted twice in quick succession, only one story is created.
- **Story address under the wrong project**: Opening a story through a project it does not belong to shows the "not found" message.
- **Owner later loses the Project Lead role**: They still own the project and can still create stories in it.
- **Unlisted point value submitted some other way**: Rejected like any other invalid input.
- **Session expires while filling in the form**: No story is created and the user is directed to log in, with a message that their session expired.
- **Special characters in title or description**: Shown exactly as typed, with line breaks in the description kept, and never interpreted as formatting or code.
- **Save failure**: If the story cannot be saved, the user sees a clear error, their input is kept, and no partial story exists.

## Requirements *(mandatory)*

### Functional Requirements

**Creating stories**

- **FR-001**: System MUST allow a project's owner to create stories in that project.
- **FR-002**: System MUST NOT allow anyone else to create stories in a project in this feature, including other Project Leads and Administrators, and MUST give them the same "not found" response as for a project that does not exist.
- **FR-003**: System MUST enforce the creation rules both when the form is opened and when it is submitted, and MUST show the create option only to users who can use it.
- **FR-004**: System MUST require a title of 1 to 200 characters after removing leading and trailing spaces, and MUST accept an optional description of up to 5,000 characters.
- **FR-005**: System MUST let the creator optionally give the story points, chosen from 1, 2, 3, 5, 8, 13, and 21, with nothing chosen beforehand. Any other value MUST be rejected. A story without points MUST be shown as not estimated.
- **FR-006**: System MUST record the project, the creating user, and the creation time for every story. A story MUST belong to exactly one project.
- **FR-007**: System MUST return the user to the project page and confirm success after creation.
- **FR-008**: System MUST keep the user's input and explain each problem next to the relevant field when a submission is rejected.
- **FR-009**: System MUST create at most one story when the same form is submitted more than once.

**Viewing stories**

- **FR-010**: System MUST list all of a project's stories on its project page, newest first, showing each title and its points, with a link to each story and a message when there are none.
- **FR-011**: System MUST provide a story view showing the title, description, points, creator's display name, creation date, and project.
- **FR-012**: System MUST allow a story to be viewed by exactly the people who can view its project, which in this feature is only its owner (feature 002, FR-010).

**General**

- **FR-013**: System MUST save stories durably so they remain available across logout, login, and session expiry.

### Key Entities *(include if feature involves data)*

- **Story**: A piece of work within one project. It has a title, an optional description, optional points, a creator, and a creation time.
- **Project** (from feature 002): Now holds zero or more stories.
- **User** (from feature 001): Can create many stories.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A project owner can go from the landing page to a newly created story in under 1 minute.
- **SC-002**: 100% of created stories appear in their project's list immediately and after logging out and back in, and in no other project.
- **SC-003**: 0% of attempts to view or create stories by people without access to the project succeed or reveal that the project exists.
- **SC-004**: 0% of rejected or repeated submissions result in a partial or duplicate story.
- **SC-005**: At least 90% of people creating their first story succeed on the first attempt without help.

## Assumptions

- Login, sessions, and roles from feature 001 and projects from feature 002 are in place and are reused.
- Only the title is required, because the request says stories "should be able to have" points and a description.
- The intended rule for the product is that a project's owner and any developer added to the project can view it and create stories in it. Adding developers does not exist yet, so developer access is out of scope here and will arrive with the feature that adds it.
- Adding or inviting people to a project, including by email, is out of scope. The invite placeholder from feature 002 (FR-015) stays as it is.
- Editing, deleting, and reordering stories are out of scope, as editing and deleting were for projects in feature 002, and will be specified separately. Points therefore cannot be changed after a story is created.
- Assigning stories to people, story status, sprints, boards, comments, and point totals are out of scope.
- Linking stories to Git and breaking stories into tasks are out of scope; both are planned as later features.
- Administrators seeing all projects remains deferred, as decided in feature 002. An Administrator can see a project only if they own it.
- The expected volume is small: up to a few hundred stories per project.
