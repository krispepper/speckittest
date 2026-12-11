# Feature Specification: Create Project & Membership Management

**Feature Branch**: `002-create-project`

**Created**: 2026-12-10

**Status**: Draft

**Input**: User description: "feature name Create Project: Story: As a project lead or developer, I want to be able to create a project so that I can have a shared development and story environment. Acceptance Criteria: A person becomes a lead when they create a project; Project lead can manage members of a project; Project lead can be changed; There can be more than one project lead on a project; I can add anyone else I want to the project leads."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Create a Project and Become Project Lead (Priority: P1)

As a project lead or developer, I want to create a new project so that my team has a shared development and story environment, and I automatically become a project lead for that project.

**Why this priority**: Project creation is the core entry point for establishing a shared workspace and sets the initial ownership/lead relationship required for all downstream project administration.

**Independent Test**: Can be tested by logging in as a user (whether initially a `Student` developer or already a `Project Lead`), creating a new project with a valid name, and verifying that the project persists and the creator appears as a project lead for that project (and sees `Project Lead` in their visible roles).

**Acceptance Scenarios**:

1. **Given** an authenticated user (developer/student or existing project lead), **When** they submit a valid project name to create a new project, **Then** the project is created and persisted, and the creator is automatically recorded as a project lead of that project.
2. **Given** an authenticated user who previously held only the `Student` role, **When** they create a project, **Then** they become a project lead for that project and `Project Lead` is reflected among their visible roles.
3. **Given** an unauthenticated visitor, **When** they attempt to create a project, **Then** they are directed to log in first and no project is created.

---

### User Story 2 - Manage Project Members (Priority: P1)

As a project lead, I want to view, add, and remove members on my project so that collaborators can participate in the shared project environment.

**Why this priority**: A shared project environment provides team value only once a lead can assemble and maintain the roster of participating members.

**Independent Test**: Can be tested by signing in as a project lead on an existing project, adding a member, verifying the member appears in the project member list and can access the project, and then removing a non-lead member and verifying access is revoked.

**Acceptance Scenarios**:

1. **Given** an authenticated project lead of a project, **When** they add a user (either an existing registered user or a valid Google/Gmail email address not yet registered) as a member of that project—either during setup or at any time later in the project's lifecycle, **Then** the member is persisted on the project (active immediately if already registered, or pending activation upon first login) and appears in the project's member roster.
2. **Given** an authenticated project lead of a project, **When** they remove a non-lead member from the project, **Then** the user is removed from the project's member roster and no longer has access to that project's workspace.
3. **Given** a project member who is not a project lead on that project, **When** they attempt to add or remove members, **Then** the action is denied with a clear permission message and the roster remains unchanged.

---

### User Story 3 - Add Multiple Project Leads and Change Project Leads (Priority: P1)

As a project lead, I want to add anyone I choose as a project lead, allow multiple project leads simultaneously, and change who leads the project so that leadership can be shared or handed off smoothly.

**Why this priority**: All lead-management acceptance criteria—multiple concurrent leads, adding anyone else to leads, and changing leads—are essential to flexible team governance and preventing single-point-of-failure lockouts.

**Independent Test**: Can be tested by having an existing project lead add another person directly as a project lead (verifying both leads exist simultaneously), then transferring/removing one lead while the other remains active, and verifying that removing the sole remaining lead is blocked.

**Acceptance Scenarios**:

1. **Given** an authenticated project lead on a project, **When** they add another person (either an already-registered user or any valid Google/Gmail email address not yet logged in) to the project's leads—at creation or at any future time, **Then** that person is persisted as a project lead alongside existing lead(s) (activating immediately if already registered, or automatically upon their first Google login if pending).
2. **Given** a project with two or more project leads, **When** any project lead views or manages the project, **Then** all project leads are displayed and each lead has full project-lead management capabilities.
3. **Given** a project with multiple project leads, **When** a project lead removes or demotes one lead (including stepping down themselves) or transfers lead status to another user, **Then** the change persists and the remaining project lead(s) retain full lead authority.
4. **Given** a project with only one remaining project lead, **When** someone attempts to remove or demote that sole lead without assigning another lead first, **Then** the system blocks the change with a clear explanatory message so the project is never left without a lead.

---

### Edge Cases

- **Blank or invalid project name**: Creating a project with an empty/whitespace-only name or exceeding length limits fails validation with clear guidance and creates no record.
- **Duplicate membership or lead assignment**: Adding a user who is already a member or already a project lead does not create duplicate entries; the system either confirms their current status or promotes a member to lead cleanly.
- **Self-demotion with co-leads vs as sole lead**: A lead can step down to regular member (or leave the project) only when at least one other project lead remains on the project.
- **Removing a member who is also a lead**: Removing someone who is a project lead from the project requires either demoting/removing them while another lead remains, or blocks removal if they are the sole remaining lead.
- **Non-member added directly as lead**: When a project lead adds someone who is not yet a project member directly to the project leads, that person gains project access as a lead without requiring a separate "add member first" step.
- **Pending assignment for unregistered email**: If a person added by Google/Gmail email has not logged in yet, they appear as pending in the project's roster, do not count toward the "at least one active lead" safety floor until they log in and activate their membership, and automatically gain active project access (and the `Project Lead` role if invited as a lead) on their first login; a lead can also cancel a pending assignment before first login.
- **Unauthorized user accessing project management**: Any user who is not a project lead on that specific project cannot add/remove members or alter project leads.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST allow any authenticated user (including `Student` developers and existing `Project Lead`s) to create a new project with a required project name and optional description.
- **FR-002**: System MUST automatically assign the project creator as a project lead on the newly created project upon creation.
- **FR-003**: System MUST ensure that a user who becomes a project lead on a project (either by creating one or being added as a lead) holds and sees the `Project Lead` role in accordance with the login role-visibility feature.
- **FR-004**: System MUST persist projects, project memberships, and project lead assignments across sessions.
- **FR-005**: System MUST allow any current project lead of a project to view, add, and remove members of that project at any time after project creation (supporting ongoing future additions and removals).
- **FR-006**: System MUST allow a project to have one or multiple simultaneous project leads, with no artificial cap of one lead per project.
- **FR-007**: System MUST allow any current project lead of a project to add any person they choose to that project's leads (or members) at any time by Google/Gmail email—covering both already-registered users (activated immediately) and people who have not yet logged into the application (stored as a pending assignment that automatically activates and grants `Project Lead` if applicable upon their first Google login).
- **FR-008**: System MUST allow project leads to be changed—including adding new leads at any future time, promoting existing members to lead, demoting a lead to regular member, cancelling pending lead invitations, or removing a lead—provided at least one active project lead remains on the project.
- **FR-009**: System MUST prevent any action that would leave an active project with zero active project leads (pending, unactivated lead invitations do not satisfy the minimum active lead requirement).
- **FR-010**: System MUST restrict project member management and project lead management exclusively to authenticated users who are currently project leads on that project.
- **FR-011**: System MUST surface clear, actionable feedback for validation errors, missing permissions, duplicate entries, or attempts to remove the sole remaining project lead.

### Key Entities *(include if feature involves data)*

- **Project**: Represents a shared development and story workspace created by a user, having a name, optional description, creation timestamp, members, and one or more project leads.
- **Project Membership**: Represents an active or pending association between a `Project` and either an existing `User` (from `001-user-login`) or an invited Google/Gmail email address (activating automatically on first login), capturing whether the participant is a regular member and/or a project lead on that specific project.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An authenticated user can create a new project and see themselves listed as its project lead in under 15 seconds.
- **SC-002**: 100% of newly created projects immediately have the creator assigned as a project lead with no manual follow-up step.
- **SC-003**: A project lead can add or change project members and project leads (including supporting 2+ concurrent leads) and see the updated roster immediately in 100% of valid operations.
- **SC-004**: 0% of projects can enter a state with zero project leads, and 0% of non-lead users can alter project membership or leadership.

## Assumptions

- **Feature scope boundary**: This specification covers creating a project and managing its members and project leads. Authoring user stories within the shared project environment and configuring/syncing a target GitHub repository for that project will be specified in subsequent feature specification(s) (e.g., `003-...`).
- **Authentication dependency**: Users authenticate via the login capability defined in `001-user-login` (Google/Gmail identity with persistent user records and at least one role).
- **Project visibility**: Users only see and interact with projects they belong to (as a member or lead), unless future public/discovery features expand visibility.
- **Multiple project leads have peer authority**: All project leads on a given project share equal authority to manage members and leads on that project (no special "immutable super-owner" hierarchy beyond preventing a zero-lead project).
