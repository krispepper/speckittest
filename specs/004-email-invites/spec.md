# Feature Specification: Email Invites

**Feature Branch**: `004-email-invites`

**Created**: 2026-12-28

**Status**: Draft

**Input**: User description: "email invites, research if we can use google oauth to do inivte emails"

## Clarifications

### Session 2026-12-28

- Q: Who do the invitation emails come from? → A: One Gmail account used only by Sprint Board, which the team will create. Each email names the person who sent the invitation.
- Q: What should people see when they join from an email? (added during implementation) → A: A pop-up saying they are joining the project, whether or not they already have an account or other projects, and they must be listed under Developers.
- Q: Can an owner undo an invitation? → A: Yes. Owners can cancel pending invitations and remove developers from the project.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Invite a Developer by Email (Priority: P1)

As a project owner, I want to invite developers to my project by email, whether or not they already use Sprint Board, so that my team can work on it with me.

**Why this priority**: Nobody but the owner can reach a project today, so a team cannot use Sprint Board together until people can be invited.

**Independent Test**: Can be tested by logging in as a project's owner and inviting one person who has an account and one who does not, then verifying that both receive an email, that the first is listed on the project straight away, and that the second is listed as pending.

**Acceptance Scenarios**:

1. **Given** a project's owner on its project page, **When** they invite the email of a person who has an account, **Then** that person is added as a developer immediately, is emailed a link to the project, and appears in the project's list of people.
2. **Given** a project's owner, **When** they invite an email that has no account, **Then** an invitation is saved and emailed to that address, and the owner sees it listed as pending.
3. **Given** a project's owner, **When** they submit an empty or invalid email, their own email, or the email of someone already on the project, **Then** nothing changes, no email is sent, a message explains why, and what they typed is kept.
4. **Given** a pending invitation, **When** the owner chooses to send it again, **Then** another email goes to the same address and there is still one invitation.
5. **Given** an email that cannot be sent, **When** the owner invites someone, **Then** the person is still added or the invitation still saved, and the owner is told that the email was not sent.

---

### User Story 2 - Join a Project from an Invitation (Priority: P1)

As a person who has been invited, I want to go from the email to the project, creating an account on the way if I need one, so that I can start working without anyone setting me up.

**Why this priority**: An invitation is only useful if the person who receives it can act on it.

**Independent Test**: Can be tested by inviting an address that has never been used with Sprint Board, following the link in the email, signing in with the Google account for that address, and verifying that the project opens.

**Acceptance Scenarios**:

1. **Given** a person with a pending invitation and no account, **When** they follow the link and sign in with a Google account that has the invited address, **Then** their account is created with the Developer role, they are added to the project and taken to its page, and the invitation is no longer pending.
2. **Given** a person who has an account but is not logged in, **When** they follow the link in their email and sign in, **Then** they are taken to the project's page.
3. **Given** anyone who follows the link, **When** they sign in with a different address from the invited one, **Then** they are not added and see the same "not found" message as for a project that does not exist.
4. **Given** a person who was invited, with or without an account beforehand, **When** they open the project for the first time, **Then** a pop-up tells them they are joining it, and they are listed under Developers for everyone who can view the project. The pop-up is not shown again.

---

### User Story 3 - Work on a Project as a Developer (Priority: P1)

As a developer on a project, I want to find it, see its stories, and add my own so that I can take part in the team's work.

**Why this priority**: Features 002 and 003 allow only the owner to see a project and its stories. Joining a project means nothing until that changes.

**Independent Test**: Can be tested by adding a developer to one of two projects, logging in as that developer, and verifying that only that project is listed, that its stories can be opened, and that a new story can be added.

**Acceptance Scenarios**:

1. **Given** a developer on a project, **When** they open the landing page, **Then** the project is listed there and opens to its project page.
2. **Given** a developer on a project, **When** they open the project page, **Then** they see its details, its stories, and who is on it, but no pending invitations and no way to invite people.
3. **Given** a developer on a project, **When** they add a story, **Then** it is saved with them as its creator, and the owner and everyone else on the project can see it.
4. **Given** a developer who is not on a project, **When** they open it, its stories, or its story form directly, **Then** they see the same "not found" message as for a project that does not exist.

---

### User Story 4 - Undo an Invitation (Priority: P2)

As a project owner, I want to cancel a pending invitation or remove a developer so that a mistyped address or a change in the team does not leave someone with access they should not have.

**Why this priority**: Invitations do not expire, so without this a mistake would be permanent. It depends on inviting people first.

**Independent Test**: Can be tested by cancelling a pending invitation and verifying that signing in with that address gives no access, then removing a developer and verifying that they can no longer open the project while their stories remain.

**Acceptance Scenarios**:

1. **Given** a pending invitation, **When** the owner cancels it, **Then** it is no longer listed, and signing in with that address does not add the person to the project, even through the link in the email.
2. **Given** a developer on the project, **When** the owner removes them, **Then** they are no longer listed on the project, and the project and its stories show them the same "not found" message as for a project that does not exist.
3. **Given** a removed developer who created stories, **When** anyone on the project views those stories, **Then** the stories are unchanged and still show them as creator.
4. **Given** a person whose invitation was cancelled or who was removed, **When** the owner invites them again, **Then** it works as for anyone else.
5. **Given** a developer on the project who is not its owner, **When** they try to cancel an invitation or remove someone directly, **Then** it is denied and nothing changes.

---

### Edge Cases

- **Email typed in a different case or with extra spaces**: Matches the same person.
- **Same person invited twice at once**: They are on the project, or have a pending invitation to it, only once, and get one email.
- **Pending address invited again**: Treated as sending the invitation again.
- **Sent again too soon**: If the last email to that address for that project went out less than a minute ago, no email is sent and the owner is told it was already sent.
- **Daily limit reached**: No email is sent, the person is still added or the invitation still saved, and the owner is told. A pending invitation can be sent again the next day; for someone already added, the owner is asked to share the project's link themselves.
- **Address does not exist or the email bounces**: The invitation stays pending. Sprint Board does not detect this.
- **Invited person signs in without using the link**: They are still added, because the invitation belongs to the address.
- **Email forwarded to someone else**: The link alone gives no access; only signing in with the invited address does.
- **Invitations to several projects**: All of them take effect when the person signs in.
- **Invitation cancelled after the person has joined**: They are already a developer on the project. The owner is told so and can remove them instead.
- **Invitation cancelled or developer removed twice**: The second attempt changes nothing and does not cause an error.
- **Developer removed while adding a story**: The story is not saved and they see the "not found" message.
- **Existing user added while logged in**: They can see the project the next time they load a page, without logging in again.
- **Owner later loses the Project Lead role**: They still own the project and can still invite people to it.
- **Special characters in a project or person's name**: Shown in the email exactly as typed and never interpreted as formatting, links, or extra recipients.
- **Session expires while filling in the form**: Nothing is saved or sent, and the user is directed to log in with a message that their session expired.

## Requirements *(mandatory)*

### Functional Requirements

**Inviting**

- **FR-001**: System MUST allow a project's owner, and nobody else, to invite a developer to it by email address, ignoring letter case and surrounding spaces. The address MUST NOT be the owner's or that of someone already on the project.
- **FR-002**: System MUST add an invited person to the project immediately if a user with that email exists. Otherwise it MUST save a pending invitation for that address, with at most one per project and address.
- **FR-003**: System MUST let the owner send a pending invitation again.
- **FR-004**: System MUST allow a project's owner, and nobody else, to cancel a pending invitation and to remove a developer from the project. A removed developer MUST lose access from their next page load. Their stories MUST stay in the project with them as creator. No email is sent in either case.

**The email**

- **FR-005**: System MUST email the invited address, naming the project and the person who invited them, with a link to the project. For someone without an account, the email MUST explain that they need to sign in with a Google account that has that address.
- **FR-006**: System MUST send every invitation email from a single address that belongs to Sprint Board, never from an owner's own account, and MUST NOT ask owners for permission to send email.
- **FR-007**: System MUST keep the membership or invitation if the email cannot be sent, and MUST tell the owner that it was not sent.
- **FR-008**: System MUST NOT send more than one email for the same project and address within a minute, or more than 50 invitation emails for one owner in 24 hours.

**Joining**

- **FR-009**: System MUST add a person to every project they have a pending invitation for when they log in with the invited address as their verified email. Holding the link MUST NOT give access by itself. An account created this way follows the same rules as any other first login (feature 001).
- **FR-010**: System MUST take a person who follows the link to the project after they sign in, if they have access to it.

**Working on a project**

- **FR-011**: System MUST allow developers on a project to view it and its stories, and to create stories in it, extending the owner-only rules of features 002 (FR-010) and 003 (FR-001, FR-002, FR-012). Everyone else MUST still receive the same "not found" response as for a project that does not exist.
- **FR-012**: System MUST list the projects a user is on, as well as any they own, on their landing page, newest first, each project once.
- **FR-013**: System MUST show the owner and the display names of the developers on the project page to everyone who can view it. The invite form, pending invitations, invited addresses, and the options to cancel or remove MUST be shown only to the owner. The form replaces the invite placeholder from feature 002 (FR-015).
- **FR-014**: System MUST save project memberships and pending invitations durably so they remain available across logout, login, and session expiry.

- **FR-015**: System MUST show a developer a pop-up saying that they are joining the project the first time they open it, naming the project and its owner. This MUST happen whether or not they already had an account or are on other projects. It MUST be easy to close and MUST NOT appear again unless they are removed and added again.

### Key Entities *(include if feature involves data)*

- **Project Membership**: The fact that a particular developer is on a particular project. It records who added them and when. A user is on a given project at most once, and a project's owner is not also one of its developers.
- **Project Invitation**: A pending offer for one email address to join one project. It records who sent it and when, and when the last email went out. It becomes a project membership when that address logs in.
- **Project** (from feature 002): Now has zero or more developers in addition to its single owner.
- **User** (from feature 001): Can be on many projects.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A project owner can invite a developer in under 30 seconds.
- **SC-002**: At least 95% of invitation emails arrive within 2 minutes.
- **SC-003**: A person without a Sprint Board account can go from opening the email to seeing the project in under 2 minutes, given an existing Google account.
- **SC-004**: 0% of people who sign in with an address that was not invited gain access to a project or learn that it exists.
- **SC-005**: 0% of repeated or simultaneous invitations result in a duplicate membership or invitation.
- **SC-006**: 100% of cancelled invitations and removed developers have no access to the project from their next page load.
- **SC-007**: At least 90% of invited people reach the project on their first attempt without help.

## Assumptions

- Login, sessions, and roles from feature 001, projects from feature 002, and stories from feature 003 are in place and are reused.
- "Create an account" means signing in with Google for the first time, as in feature 001. No separate sign-up form or password is added.
- Every user holds the Developer role from their first login (feature 001, FR-004), including those who join through an invitation.
- An existing user is added without having to accept, because the owner decides who is on the project.
- An owner can tell whether an address has an account from whether the person is added or pending. This is acceptable; the Grant Project Lead screen already reveals the same.
- Pending invitations do not expire.
- The team creates and looks after the Gmail account that sends the emails, and keeps its credentials out of version control. If its access to send email is lost, inviting still works but emails are reported as not sent until the access is restored.
- Replies to invitation emails go to that account; Sprint Board does not read them.
- The expected volume is small: tens of people per project and well under 100 invitation emails a day in total.
- Declining an invitation, leaving a project, inviting people as Project Leads, co-leads, and any other kind of notification email are out of scope.
- Administrators seeing all projects remains deferred, as decided in feature 002. An Administrator can see a project only if they own it or are on it as a developer.
