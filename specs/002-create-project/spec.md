# Feature Specification: Create Project

**Feature Branch**: `002-create-project`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "new feature titled create project"

## Clarifications

### Session 2026-12-27

- Q: Who can create projects? → A: Project Leads only.
- Q: How should a project's GitHub repository be handled? → A: Leave it to a later feature.
- Q: Who can view a project? → A: Developers can see projects they are on, Project Leads can see their own projects, and Administrators can see all projects. Only the owner's access is built in this feature; Developer and Administrator access is deferred.
- Q: Can a project have more than one Project Lead, or only the person who created it? → A: Only the creator, as the single owner, for now; co-leads can come with the later membership feature.
- Q: What information should a Project Lead enter when creating a project, beyond a name and an optional description? → A: A sprint length, for later sprint features to use; also show placeholder UI for inviting people.

### Session 2026-12-28

- Q: Which sprint lengths can a Project Lead choose from? → A: Any whole number of weeks the lead types in.
- Q: If a Project Lead makes a mistake when creating a project, how can they fix it? → A: They can't yet; editing and deleting both come in a later feature.
- Q: What should people who aren't Project Leads see in the projects area of the landing page? → A: A projects section with a short message, such as "You're not on any projects yet", and no create option.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Create a Project (Priority: P1)

As a project lead (`lead`), I want to create a project with a name, a short description, and a sprint length so that my team's work has a place to live in Sprint Board.

**Why this priority**: Projects are the container that later work, such as team membership and user stories, will belong to. Nothing else in the product can be organized until one exists.

**Independent Test**: Can be tested by logging in as a Project Lead, submitting the create project form with a valid name and sprint length, and verifying that the project is saved, its page is shown, and it is still there after logging out and back in.

**Acceptance Scenarios**:

1. **Given** a logged-in Project Lead, **When** they submit the form with a valid name, description, and sprint length, **Then** the project is saved with them as its owner and they are taken to the new project's page with a confirmation message.
2. **Given** a logged-in Project Lead, **When** they submit a valid name and sprint length and leave the description empty, **Then** the project is created without a description.
3. **Given** a user filling in the form, **When** they submit an empty, too long, or already used name, or an invalid sprint length, **Then** no project is created, the form explains what to fix, and everything they typed is kept.

---

### User Story 2 - Find and Open My Projects (Priority: P2)

As a project owner, I want to see the projects I created and open any of them so that I can return to a project after leaving it.

**Why this priority**: A project that cannot be found again has little value, but creation has to exist first.

**Independent Test**: Can be tested by creating two projects, logging out and back in, and verifying that both are listed on the landing page and that each opens to its own details.

**Acceptance Scenarios**:

1. **Given** a logged-in user who owns one or more projects, **When** they open the landing page, **Then** every project they own is listed by name, newest first, each entry opens that project's page, and a Project Lead also sees a way to create another.
2. **Given** a logged-in Project Lead who owns no projects, **When** they open the landing page, **Then** they see a message that they have no projects yet and a way to create one.
3. **Given** a project's owner, **When** they open its page, **Then** they see its name, description, sprint length, owner, and creation date, and a placeholder for inviting people that is clearly marked as not available yet.
4. **Given** a logged-in user who does not own a project, **When** they open that project's page directly, **Then** they see the same "not found" message as for a project that does not exist.

---

### User Story 3 - Limit Who Can Create Projects (Priority: P2)

As a system stakeholder, I want only Project Leads to create projects so that projects always have an accountable owner.

**Why this priority**: The role system from feature 001 has little effect until roles control what a user can do. The rule protects creation but depends on creation existing.

**Independent Test**: Can be tested by logging in with an account that does not hold Project Lead and verifying that the create project option is not offered, that opening the form directly is denied, and that a direct submission creates nothing.

**Acceptance Scenarios**:

1. **Given** a logged-in user without the Project Lead role, **When** they view the landing page, **Then** no option to create a project is shown and, if they own no projects, the projects section says they are not on any projects yet.
2. **Given** a logged-in user without the Project Lead role (including an Administrator who does not hold it), **When** they open the create project form directly or submit a project some other way, **Then** access is denied with a clear message and no project is created.
3. **Given** a visitor who is not logged in, **When** they try to open the create project form or a project page, **Then** they are directed to log in and no project data is shown.

---

### Edge Cases

- **Name with only spaces**: Treated as empty and rejected.
- **Invalid sprint length**: An empty value, zero, a negative number, a fraction, text, or more than 52 weeks is rejected with a message stating the allowed range.
- **Same name, different case or spacing**: "Sprint Board" and " sprint board " count as the same name for one owner, so the second is rejected.
- **Same name, different owners**: Allowed; the owner shown on the project page tells them apart.
- **Double submission**: If the form is submitted twice in quick succession, only one project is created.
- **Session expires while filling in the form**: No project is created and the user is directed to log in, with a message that their session expired.
- **Role changed while logged in**: Because roles are cached at login (feature 001, FR-003), a newly granted Project Lead role allows project creation only after the next login.
- **Owner later loses the Project Lead role**: Their existing projects remain, and they still own and can view them, but they cannot create more.
- **Mistake noticed after creation**: The project cannot be changed or removed in this feature; the owner can create another project under a different name.
- **Special characters in name or description**: Shown exactly as typed, apart from leading and trailing spaces, which are removed from both, and never interpreted as formatting or code.
- **Project does not exist or is not visible to the user**: Both cases show the same "not found" message, so the existence of a project is not revealed.
- **Save failure**: If the project cannot be saved, the user sees a clear error, their input is kept, and no partial project exists.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST allow a logged-in Project Lead to create a project by providing a name, a sprint length, and, optionally, a description.
- **FR-002**: System MUST allow project creation only for users holding the **Project Lead** (`lead`) role, MUST enforce this both when the form is opened and when it is submitted, and MUST NOT show the option to other users.
- **FR-003**: System MUST require a project name of 1 to 100 characters after removing leading and trailing spaces, and MUST limit the description to 1,000 characters.
- **FR-004**: System MUST prevent one owner from having two projects with the same name, ignoring letter case and leading or trailing spaces.
- **FR-005**: System MUST record the creating user as the project's owner, along with the creation time. In this feature, a project MUST have exactly one owner and no other Project Leads.
- **FR-006**: System MUST NOT require or ask for a GitHub repository when a project is created; linking one is left to a later feature.
- **FR-007**: System MUST take the user to the new project's page and confirm success after creation.
- **FR-008**: System MUST provide a project page showing the name, description, sprint length, owner's display name, and creation date.
- **FR-009**: System MUST list all projects owned by the logged-in user on the landing page, newest first, with a link to each, and MUST show a projects section with an empty-state message when there are none. A Project Lead MUST always be offered a way to create a project there, whether or not they own any; for any other user the empty-state message MUST say they are not on any projects yet, with no create option.
- **FR-010**: In this feature, system MUST allow a project to be viewed only by its owner. All other users MUST receive the same "not found" response as for a project that does not exist.
- **FR-011**: System MUST keep the user's input and explain each problem next to the relevant field when a submission is rejected.
- **FR-012**: System MUST save projects durably so they remain available across logout, login, and session expiry.
- **FR-013**: System MUST create at most one project when the same form is submitted more than once.
- **FR-014**: System MUST require a sprint length for every project, typed in by the Project Lead as a whole number of weeks from 1 to 52, with no value filled in beforehand. In this feature it is only stored and displayed; it does not create or schedule sprints.
- **FR-015**: System MUST show a placeholder for inviting people on the project page, clearly marked as not available yet. The placeholder MUST NOT accept input, send invitations, or store anything.

### Key Entities *(include if feature involves data)*

- **Project**: A body of work managed in Sprint Board. It has a name, an optional description, a sprint length in whole weeks, exactly one owner, and a creation time. The name is unique among its owner's projects.
- **User** (from feature 001): Can own zero or more projects. Their roles determine whether they can create one.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A Project Lead can go from the landing page to a newly created project in under 1 minute.
- **SC-002**: 100% of created projects appear in their owner's project list immediately and after logging out and back in.
- **SC-003**: 0% of creation attempts by users without the Project Lead role result in a project.
- **SC-004**: 0% of rejected or repeated submissions result in a partial or duplicate project.
- **SC-005**: At least 90% of Project Leads creating their first project succeed on the first attempt without help.

## Assumptions

- Login, sessions, and roles from feature 001 (User Login & Role Visibility) are in place and are reused unchanged.
- The user who creates a project is its owner. Transferring ownership is out of scope.
- Editing, archiving, and deleting projects are out of scope and will be specified separately.
- The intended viewing rule for the product is: Developers see projects they are on, Project Leads see their own projects, and Administrators see all projects. Developer access depends on project membership, which does not exist yet, so Developer and Administrator access are both out of scope here and will be specified separately.
- Linking a project to a GitHub repository is out of scope and will be specified separately.
- Joining a project, inviting members, assigning developers, and adding co-leads are out of scope and will be specified separately; only the non-working invite placeholder (FR-015) is included.
- Sprints, boards, and user stories within a project are out of scope; only the sprint length setting is stored (FR-014).
- There is no limit on how many projects a user can own; the expected volume is small (tens of projects per user at most).
- Users access the application through a standard web browser, as in feature 001.
