# Feature Specification: UI Pass

**Feature Branch**: `005-ui-pass`

**Created**: 2026-12-28

**Status**: Draft

**Input**: User description: "new feature quick ui pass, lets just do a generic ui pass to make this look a little more understandable / clean looking we will iterate later go for generic asana/ gira style for now no new features or placehodler ui just what we have now"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Understand and Use a Project Page (Priority: P1)

As someone on a project, I want its page laid out like a familiar project tool so that I can see its stories, its people, and what I can do at a glance.

**Why this priority**: The project page holds the most information and the most actions, and today it is one long column of plain text. It is where a clearer layout helps most.

**Independent Test**: Can be tested by opening a project with several stories, developers, and pending invitations, as its owner and as a developer, and verifying that each kind of information has its own clearly titled area and that every action available before is still there and works.

**Acceptance Scenarios**:

1. **Given** a project with stories, **When** someone on it opens the page, **Then** the stories are the main content, shown as rows with the title and points lined up, and the project's details and people are in separate, titled areas.
2. **Given** a project's owner, **When** they open the page, **Then** adding a story stands out as the main action, and inviting, sending again, cancelling, and removing are in the people area and look less prominent.
3. **Given** a developer on the project, **When** they open the page, **Then** they see the same layout without the owner's actions, with no gaps or disabled controls where those would be.
4. **Given** a project with no stories or no developers, **When** someone opens the page, **Then** the empty area says so in the same words as today, inside the same layout.

---

### User Story 2 - Find My Way Around (Priority: P1)

As a signed-in user, I want the same top bar and layout on every page so that I always know where I am, which account I am using, and how to get back.

**Why this priority**: Pages currently have no shared navigation, and the only way to sign out or see who is signed in is the landing page. It has already caused someone to open an invitation with the wrong account.

**Independent Test**: Can be tested by visiting every page while signed in and verifying that the top bar is the same on each, shows the right name, returns to the landing page, and signs out.

**Acceptance Scenarios**:

1. **Given** a signed-in user, **When** they open any page, **Then** a top bar shows the product name, which links to the landing page, their own name, and a way to sign out.
2. **Given** a signed-in user on a project, story, or story form page, **When** they look above the page title, **Then** they see links back to the pages it belongs to, such as their projects and the project.
3. **Given** a signed-in user, **When** they open the landing page, **Then** their projects are the main content, shown as a list of clearly separate items, and their roles are visible but secondary.
4. **Given** a visitor who is not signed in, **When** they open the sign-in page, **Then** they see a simple centered panel with the product name and one clear button, and no user name or sign-out option.

---

### User Story 3 - Fill In Forms and Read Messages Easily (Priority: P2)

As a user, I want every form, button, and message to look and behave the same way so that I know what to fill in, what went wrong, and what happened.

**Why this priority**: Forms already explain problems well, but their appearance differs between pages, and all buttons look alike whatever they do.

**Independent Test**: Can be tested by opening each form, submitting it with mistakes and then correctly, and verifying that fields, errors, buttons, and messages look the same everywhere.

**Acceptance Scenarios**:

1. **Given** any form, **When** it is shown, **Then** labels, hints, fields, and buttons are styled and spaced the same way, with one main button.
2. **Given** a form submitted with mistakes, **When** it is shown again, **Then** each field with a problem is clearly marked, with its message next to it and everything typed kept, as today.
3. **Given** any action that shows a message, **When** the next page opens, **Then** success, information, and error messages are easy to tell apart, and not by color alone.
4. **Given** a developer who opens a project for the first time, **When** the joining pop-up appears, **Then** it matches the new style and still closes with one button.

---

### Edge Cases

- **Very long names, titles, and email addresses**: Wrap inside their area without overlapping anything or making the page scroll sideways. The account name in the top bar is cut after two lines; the landing page shows it in full.
- **Long lists**: A project with 300 stories, or a user with 50 projects, stays readable.
- **Phone-sized screens**: Areas shown side by side on a computer are stacked, with stories before details and people.
- **Zoomed or enlarged text**: At 200% zoom, everything can still be read and used.
- **Keyboard only**: Every link, button, and field can be reached in a sensible order, and it is always visible which one is selected.
- **Error pages**: Use the same layout. The "not found" page stays identical whether something is hidden or does not exist.
- **Someone is signed out or their session expires**: Pages shown afterwards have no user name or sign-out option.
- **Dark mode**: Pages keep the same light appearance.

## Requirements *(mandatory)*

### Functional Requirements

**Scope**

- **FR-001**: System MUST apply one consistent visual style to every existing page: sign-in, landing, create project, project, add story, story, Grant Project Lead, and all error pages.
- **FR-002**: System MUST keep every existing action, rule, address, message text, and permission unchanged. In particular, nobody MUST see information or actions that they cannot see today.
- **FR-003**: System MUST NOT show anything that does not work yet, such as inactive menu items, empty boards, sample content, search boxes, or "coming soon" labels.

**Layout and navigation**

- **FR-004**: System MUST show signed-in users the same top bar on every page, with the product name linking to the landing page, their display name, and a sign-out button. Signed-out visitors MUST NOT see the name or button.
- **FR-005**: System MUST show links from a project, story, or form page back to the pages above it, replacing today's separate "back" links.
- **FR-006**: System MUST group each page's information into clearly titled areas with the page's main content first, as described in User Stories 1 and 2.
- **FR-007**: System MUST show stories and projects as lists of clearly separate items that open when their title or name is chosen. Story points MUST be shown as a small label lined up across the list, with "Not estimated" for stories without points.
- **FR-008**: System MUST make at most one action per area look like the main one, and MUST make actions that remove or cancel something look different from the rest.

**Forms and messages**

- **FR-009**: System MUST style labels, hints, fields, field errors, and buttons the same way in every form.
- **FR-010**: System MUST make success, information, and error messages distinguishable without relying on color alone.

**Usable by everyone**

- **FR-011**: Every page MUST be usable without sideways scrolling at screen widths from 320 to 1,920 pixels, and at 200% zoom on a computer.
- **FR-012**: Text MUST have a contrast ratio of at least 4.5 to 1 against its background, or 3 to 1 for large text, and for the edges of fields and buttons.
- **FR-013**: Every action MUST work with the keyboard alone, with a clearly visible marker on the selected item. Existing screen reader labels and error links MUST be kept.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of the actions available before this change are still available to the same people and give the same results.
- **SC-002**: A person who has not used Sprint Board before can point out a project's stories, its people, and how to add a story within 10 seconds of seeing its page.
- **SC-003**: From any page, a signed-in user can reach the landing page or sign out in one step.
- **SC-004**: 100% of pages meet the width, zoom, contrast, and keyboard requirements (FR-011 to FR-013).
- **SC-005**: Pages appear as quickly as before: every page, including a project with 300 stories, opens within 1 second on a normal connection.
- **SC-006**: The user and at least one other team member agree that the new pages look cleaner and are easier to understand than the old ones.

## Assumptions

- "Asana / Jira style" means the general look of modern project tools: a light background, a simple top bar, white panels, compact list rows, small labels, and one accent color. It does not mean copying either product's logo, colors, icons, or exact design.
- Showing the user's name and sign-out button on every page moves what the landing page already has. It is not treated as a new feature.
- This is a first pass, and the look will be refined later. A custom brand, logo, dark mode, and a theme setting are out of scope.
- New features are out of scope, including boards, columns, dragging, sprints, story status, assigning people, search, filters, sorting, and editing or deleting.
- Titles, headings, and link names may change where the new layout needs it. Message wording stays the same.
- Invitation emails stay as plain text and are not changed.
- Users have an up-to-date version of a common web browser.
