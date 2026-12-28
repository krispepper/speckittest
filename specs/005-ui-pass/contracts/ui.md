# Contract: User Interface

**Feature**: `005-ui-pass` | **Plan**: [../plan.md](../plan.md)

Routes, statuses, messages and permissions are defined by the contracts of features 001 to 004 and do not
change. This contract defines what every page looks like.

## Mockups

Real HTML pages with sample content, using [the planned stylesheet](../mockups/styles.css). The finished
pages should match them closely; small differences are fine.

| Project page, as its owner | Project page, as a new developer |
|---|---|
| ![Project page as owner](../mockups/project-owner.png) | ![Project page with the joining pop-up](../mockups/project-developer.png) |

| Landing page | Form with mistakes and messages |
|---|---|
| ![Landing page](../mockups/home.png) | ![Add story form](../mockups/form.png) |

| Sign in | Project page on a phone |
|---|---|
| ![Sign-in page](../mockups/sign-in.png) | ![Project page on a phone](../mockups/phone.png) |

## Every page

| Part | Signed in | Not signed in |
|---|---|---|
| Top bar | "Sprint Board" linking to `/`, display name, "Sign out" button | "Sprint Board" linking to `/` |
| Messages | Above everything else in the page, each with its symbol and color | the same |
| Breadcrumbs | Links to the pages above, in a `<nav>` labeled "Breadcrumb" (see below) | none |
| Title | One `<h1>` | the same |

- The top bar's sign-out button is a form that posts to `/logout` with a CSRF token.
- "Signed in" means a valid session. A page shown because the session ended counts as not signed in.
- Nothing is shown that doesn't work (FR-003).

## Each page

| Page | Breadcrumbs | Main content | Side column | Main action |
|---|---|---|---|---|
| Sign in | — | Centered panel | — | Sign in with Google |
| Landing | — | "Your projects" list, or the existing empty message | "Your roles" as labels; "Grant Project Lead" link for Project Leads | Create project (Project Leads) |
| Create project | Projects | Form | — | Create project |
| Project | Projects | Description under the title; "Stories" list, or the empty message | "Details", then "People" | Add story |
| Add story | Projects / project name | Form | — | Add story |
| Story | Projects / project name | Description, if any, then details | — | none |
| Grant Project Lead | Projects | Form | — | Grant Project Lead |
| Errors | — | Centered panel with the existing text and "Back to Sprint Board" link | — | none |

"Projects" links to `/`. Breadcrumbs replace the "Back to…" links on every page except errors.

**People panel**: "Developers" for everyone who can see the project. For the owner only: each developer's
email and "Remove", then "Pending invitations" with "Send again" and "Cancel", then "Invite a developer".
Other people see no gap or disabled control in their place.

## Components

| Component | Rule |
|---|---|
| Panel | White, thin border, `<h2>` title. A main action sits beside the title |
| Story and project rows (FR-007) | One line each when they fit. The title is the link; points are in a label of fixed width on the right |
| Buttons | Main, ordinary or undo (research R7). At most one main button per panel |
| Fields | Label, hint, error, then the control, in that order. A wrong field has a thicker red edge, a tinted background and its message |
| Pop-up | Same content and behavior as feature 004 (FR-015), in the new style |

## Sizes

| Width | Layout |
|---|---|
| 896 pixels (56rem) and wider | Main and side columns |
| Narrower, down to 320 pixels | One column: main content, details, people |

Long text wraps inside its area. The account name in the top bar is cut after two lines.
