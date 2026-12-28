# Research: UI Pass

**Feature**: `005-ui-pass` | **Date**: 2026-12-28 | **Plan**: [plan.md](./plan.md)

Decisions from features [001](../001-user-login/research.md) to
[004](../004-email-invites/research.md) still apply. Items marked **Verified** were checked on 2026-12-28
with the mockups in Chrome, or by running the app's code.

## R1. Hand-written CSS

- **Decision**: One stylesheet of about 150 lines, using the device's own font. No framework, icon set,
  web font or build step.
- **Rationale**: The app has eleven simple pages. A framework would add a dependency or an outside
  request, and its look would have to be overridden anyway. Principle V asks for the simple option.
- **Alternatives considered**: Tailwind needs a build step or a script from another site. Bootstrap and
  Pico are larger than the styles we need and look like themselves.

## R2. Styles inside the page

- **Decision**: Keep the styles in their own file, `app/templates/_styles.css`, and include them in the
  page's `<style>` element as today.
- **Rationale**: About 6 KB per page is less costly than a second request, which could also start a second
  serverless instance. There is no caching or static-file setup to get wrong on deployment, where every
  address is sent to the Flask app.
- **Alternatives considered**: A static file can be cached, which is worth it once the styles grow. Moving
  to one later changes a single line.

## R3. Who is signed in

- **Decision**: One context function in the app factory gives every template `signed_in_name`: the
  session's display name when `validate_session()` is `VALID`, otherwise nothing. `base.html` shows the
  name and sign-out form only when it is set.
- **Rationale**: Error pages are shown outside any Blueprint, so passing the name from each route would
  miss them. It reads only the signed cookie, so it works when the database is down.
- **Sign out**: the same form and route as today, moved from the landing page to the top bar.

## R4. Hidden and missing pages must stay identical (FR-002)

- **Problem** (**Verified**): the sign-out form has a CSRF token, which contains the time it was made. Two
  copies of the not-found page therefore differ by that token.
- **Decision**: Accept it. The token depends on the time and session, never on whether something exists, and
  always has the same length. The tests that compare these pages will ignore the token's value and
  still require everything else to match.
- **Alternatives considered**: Leaving the sign-out form off error pages breaks FR-004.

## R5. Layout

- **Decision**: A main column with a 21rem side column from 56rem wide, and a single column below that, in
  the order main content, details, people. Forms and single stories use a narrower page.
- **Rationale**: The HTML order is the reading, keyboard and phone order, so nothing is reordered by CSS.
- **Verified**: no sideways scrolling at 320, 375, 640, 895, 896, 1,280 and 1,920 pixels, including a page with
  names, titles and an address at their maximum lengths. 200% zoom on a 1,280-pixel screen is the same as
  640 pixels.
- **Long account names**: a 255-character name squeezed the sign-out button, so the name is limited to two
  lines in the top bar. The landing page still shows it in full.

## R6. Colors and focus

- **Decision**: Light only, with indigo as the accent. All colors are named once at the top of the
  stylesheet. Every focused control gets a 3-pixel outline.
- **Verified**: every text and background pair is at least 5.7 to 1, above the 4.5 required, and field and
  button edges are at least 3.4 to 1, above the 3 required.
- **Rationale**: Jira is known for blue and Asana for coral, so indigo avoids copying either. Named colors
  make the next design pass, or dark mode, a small change.

## R7. Buttons and messages (FR-008, FR-010)

- **Decision**:
  - **Main** (filled): at most one per panel: Add story, Create project, Sign in with Google, Get started,
    and the submit button of a form page.
  - **Ordinary** (outlined): Send invitation, Send again, Sign out.
  - **Undo** (outlined, red text): Remove, Cancel.
  - Messages have a symbol as well as a color: ✓, i or !. The symbols are decoration; screen readers get
    the message text, as today. Each symbol is given twice in the stylesheet, first in a form that older
    browsers understand, so no browser is left with color alone.
- **Rationale**: In the first mockup, solid red outlines on every Remove button drew more attention than
  the stories.

## R8. Keeping behavior safe while markup changes

- **Decision**: Keep field names, IDs, form addresses, message text, `aria-*` attributes, and the `stories`,
  `projects`, `people` and `roles` list classes. Change a test only where it checks markup that this plan
  changes, never what it proves.
- **Rationale**: The 532 existing tests are the evidence for SC-001, that every action still works.
