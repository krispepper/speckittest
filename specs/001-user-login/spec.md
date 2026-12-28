# Feature Specification: User Login & Role Visibility

**Feature Branch**: `001-user-login`

**Created**: 2026-12-09

**Status**: Draft

**Input**: User description: "My first feature is the ability to Login. Story: As a developer intending to join a project, a project lead looking to manage a project, or an administrator overseeing the system I want to log in to allow my data to persist so that I can effectively develop a product. Acceptance Criteria: Once I am logged in, my roles can be seen. If I have more than one role, all roles can be seen. I cannot be logged in without a role. Roles are developer (dev), project lead (lead), and administrator (admin)."

## Clarifications

### Session 2026-12-14

- Q: Should login accept any valid Google account (including university or organization Google Workspace domains), or only @gmail.com email addresses? → A: Accept any valid Google account with a verified email (including Google Workspace / .edu).
- Q: When a user's assigned roles change or are all revoked while they have an active session, when must the application reflect that change? → A: Cache roles in the session at login and update them only when the user logs out and signs back in.
- Q: How does a user first get the Project Lead role? → A: Both: a deployment-configured list of email addresses bootstraps Project Leads at login, and existing Project Leads can grant Project Lead to other registered users through an in-app screen.
- Q: What should identify a returning user as the same person: their Google account's permanent ID or their email address? → A: The permanent Google account ID; the email is stored, unique, and updated at each login.
- Q: How long should a login session last before the user has to sign in again? → A: 7 days after login, fixed (not extended by activity).
- Q: Where should a logged-in user's roles be shown? → A: Only on the landing page shown after login (not on every page).
- Q: Should the set of roles be fixed in the application or stored as data? → A: Stored as data in a roles list, seeded with Student and Project Lead, so roles can be added later; each role has a key and a display label, and records who created it and when.
- Q: Who is recorded as the creator of a user account? → A: Nobody for now: users create their own account on first Google login, so the creator is left empty.

### Session 2026-12-21

- Q: Which roles does the system start with? → A: Developer (`dev`, the default for new accounts), Project Lead (`lead`), and Administrator (`admin`), replacing Student (adopted from the merged role change on `main`).
- Q: How does a user become an Administrator? → A: A deployment-configured list of Administrator email addresses grants the role at login (like the Project Lead list); there is no in-app way to grant Administrator in this feature.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Sign In with Persistent Identity (Priority: P1)

As a developer (`dev`) intending to join a project, a project lead (`lead`) looking to manage a project, or an administrator (`admin`) overseeing the platform, I want to log in using my Google account so that my identity, roles, and project data persist across sessions.

**Why this priority**: Logging in is the foundational entry point for all authenticated workflows and data persistence in the application.

**Independent Test**: Can be tested by signing in with a valid Google account that has an assigned role, refreshing or ending and restarting the session, and verifying the same user identity and persisted data remain associated with the account.

**Acceptance Scenarios**:

1. **Given** an unauthenticated user with a valid Google account with a verified email and at least one assigned role, **When** they initiate and complete login, **Then** they enter an authenticated session and their user record is persisted for future visits.
2. **Given** a returning user who previously logged in and logged out (or whose session expired), **When** they log in again with the same Google account, **Then** their previously saved profile, roles, and associated data remain intact.

---

### User Story 2 - View All Assigned Roles When Logged In (Priority: P1)

As a logged-in user, I want to see my assigned role(s)—and all of them if I have more than one—so that I can confirm the capacities in which I am participating.

**Why this priority**: Role visibility is explicitly required by the feature acceptance criteria and lets multi-role users (e.g., holding combinations of Developer, Project Lead, and Administrator) verify all active roles immediately upon sign-in.

**Independent Test**: Can be tested by logging in with (a) an account assigned one role and (b) an account assigned multiple roles, and verifying that every assigned role is visibly displayed in the UI after login.

**Acceptance Scenarios**:

1. **Given** a logged-in user with a single assigned role (such as `Developer (dev)`, `Project Lead (lead)`, or `Administrator (admin)`), **When** the landing page loads after login, **Then** that role is clearly visible on it.
2. **Given** a logged-in user with multiple assigned roles (such as both `Developer (dev)` and `Project Lead (lead)`, or all three roles including `Administrator (admin)`), **When** the landing page loads after login, **Then** all assigned roles are displayed together on it without omitting any role.

---

### User Story 3 - Prevent Login Without a Role (Priority: P1)

As a user and system stakeholder, I want login to enforce that every authenticated user has at least one role so that no one can exist in a logged-in state without a role.

**Why this priority**: Enforcing the role invariant prevents undefined authorization states and satisfies the explicit acceptance criterion that a user cannot be logged in without a role.

**Independent Test**: Can be tested by attempting to log in with an account that has no assigned roles and verifying that no active logged-in session is granted without a role.

**Acceptance Scenarios**:

1. **Given** a first-time user with a valid Google account with a verified email and no pre-assigned roles, **When** they complete external identity verification, **Then** the system automatically assigns the default `Developer` (`dev`) role to their account before establishing the logged-in session (and if role assignment fails, login is aborted so no session is ever created without a role).
2. **Given** a user whose account has zero roles (for example, if all roles were removed/revoked prior to login or role provisioning fails) or a session lacking at least one valid role, **When** they attempt to log in or access an authenticated view, **Then** access is denied (and any unroled session is terminated) so no one can enter or use authenticated views without a role.

---

### Edge Cases

- **Sign-in cancelled or consent denied**: If a user aborts Google sign-in before completion, they remain unauthenticated, see a clear status message, and can retry login.
- **Unauthenticated access attempt**: If an unauthenticated visitor navigates to a protected view, they are directed to log in without exposing any persisted user or project data.
- **Already logged in**: If an already authenticated user visits the login entry point, they are directed to the landing page showing their role(s).
- **Granting to an unknown user**: If a Project Lead tries to grant Project Lead to an email that has never logged in, the grant is rejected with a clear message (the user must log in once first).
- **Granting to an existing Project Lead**: Granting Project Lead to a user who already holds it changes nothing and reports that the user already has the role.
- **Grant while grantee is logged in**: A newly granted Project Lead role appears for the grantee after their next login (consistent with roles being cached at login).
- **Email removed from a configured role list**: Removing an email from the configured Project Lead or Administrator list does not revoke a role already granted; the lists only add roles.
- **Google account email changed**: If a returning user's Google account now reports a different email, they are recognized by their permanent Google account ID, keep their roles and data, and their stored email is updated to the new one.
- **Session expired**: If a user's 7-day session has expired, their next request to a protected view is treated as unauthenticated and they are directed to log in, with a message that their session expired.
- **Duplicate role entries**: If role data contains duplicate assignments, the UI displays each distinct role cleanly without confusing duplicates.
- **Identity provider outage**: If the external Google sign-in service is unavailable or returns an error, the user receives an actionable error message and no partial or unroled session is created.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST allow users to log in using any valid Google account with a verified email (including Google Workspace / `.edu` domains, not restricted to `@gmail.com`) without collecting or storing user passwords.
- **FR-002**: System MUST persist user identity records and role associations across sessions so returning users retain their data. A user MUST be identified by their permanent Google account ID (not their email); the user's email MUST be stored, unique across users (case-insensitive), and updated to the value Google reports at each login.
- **FR-003**: System MUST enforce that no user can enter or maintain an authenticated logged-in session without at least one assigned role; roles are loaded and cached in the session at login, and persisted role changes take effect when the user logs out and signs back in.
- **FR-004**: System MUST automatically assign the default **Developer** (`dev`) role on first login for a new Google account that has no pre-assigned roles; additional roles such as **Project Lead** (`lead`) and **Administrator** (`admin`) MUST be granted only through the mechanisms in FR-009, FR-010, and FR-011, and if default role assignment fails, login MUST fail without creating a session.
- **FR-005**: System MUST store the set of roles as data rather than fixing it in the application, seeded initially with **Developer** (`dev`), **Project Lead** (`lead`), and **Administrator** (`admin`), so that more roles can be added later; every role assigned to a user MUST exist in that set, and a single user can hold one or multiple roles simultaneously. Adding or changing roles through the application is out of scope for this feature.
- **FR-006**: System MUST display all assigned roles loaded into the authenticated user's session on the landing page shown immediately after login (which the user can return to at any time during the session); other pages are not required to show roles. When a user has multiple roles, every assigned role MUST be shown. *Changed by feature 004 (FR-010): someone who logs in after opening a project link goes to that project instead of the landing page.*
- **FR-007**: System MUST allow an authenticated user to log out, terminating their active session while preserving their persisted user and role data. A session MUST expire 7 days after login (a fixed lifetime not extended by activity), after which the user must log in again.
- **FR-008**: System MUST provide clear, user-friendly feedback when login fails, is cancelled, or cannot proceed due to missing roles.
- **FR-009**: System MUST read a deployment-configured list of Project Lead email addresses; when a user whose verified email (case-insensitive) is on the list logs in, the system MUST persist the **Project Lead** role for them in addition to **Developer** before establishing the session. The list only adds the role and never revokes it.
- **FR-010**: System MUST provide a screen, accessible only to users holding **Project Lead**, where they can grant **Project Lead** to another registered user (one who has logged in at least once) by email. Users without **Project Lead** MUST be denied access to this screen. Revoking roles is out of scope for this feature.
- **FR-011**: System MUST read a deployment-configured list of Administrator email addresses; when a user whose verified email (case-insensitive) is on the list logs in, the system MUST persist the **Administrator** role for them in addition to **Developer** before establishing the session. The list only adds the role and never revokes it. Administrator cannot be granted through the FR-010 screen or any other in-app mechanism in this feature.

### Key Entities *(include if feature involves data)*

- **User**: Represents an individual participant (developer, project lead, or administrator), uniquely identified by their permanent Google account ID, with a unique verified email and a display name that are refreshed at each login; records when the account was created and who created it (empty when the user signed themselves up, which is the only way in this feature); associated with zero or more roles, and must hold at least one to log in.
- **Role**: Represents a user capacity within the product, stored as data with a stable key and a display label (initially `dev` / Developer, `lead` / Project Lead, and `admin` / Administrator), and recording who created it (empty for the initial roles) and when; every active logged-in user must hold at least one role.
- **Role Assignment**: Links a User to a Role, recording how it was granted (default on first login, configured Project Lead list, configured Administrator list, or granted by a named Project Lead) and when.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Users with a valid Google account and at least one role can complete login and view their assigned role(s) in under 30 seconds.
- **SC-002**: 100% of users with multiple assigned roles see every one of their assigned roles displayed immediately upon login without needing additional navigation or refreshes.
- **SC-003**: 0% of login attempts without an assigned role result in an active logged-in session (100% enforcement of the role requirement).
- **SC-004**: 100% of returning users retain their identity, assigned roles, and associated data across logout and re-login cycles.

## Assumptions

- Users sign in with any valid Google account that has a verified email (including `@gmail.com` and Google Workspace / `.edu` accounts) rather than a local username and password, consistent with the project constitution.
- The initial role set, stored as data, consists of `Developer` (`dev`), `Project Lead` (`lead`), and `Administrator` (`admin`); first-time users automatically receive `Developer` on initial login, `Project Lead` is granted via the configured email list or by an existing Project Lead (FR-009, FR-010), and `Administrator` is granted only via the configured administrator email list (FR-011). Role revocation, an in-app way to grant `Administrator`, and other role-specific permissions will be defined in subsequent specifications.
- The configured Project Lead and Administrator email lists are deployment settings (environment variables), not committed to the repository.
- Users access the application via a standard web browser with active internet connectivity and session cookie support.
- Sessions remain active across page reloads and browser restarts until the user logs out or 7 days have passed since login.
