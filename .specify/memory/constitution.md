# Sprint Board Constitution

## Core Principles

### I. Modular MVC & Blueprint Architecture

All application features MUST follow the Model-View-Controller (MVC) pattern with clear separation
between data models and persistence (Models), rendered templates/UI responses (Views), and HTTP
request routing and input validation (Controllers). Every feature domain MUST be organized as a
self-contained Flask Blueprint registered through the application factory. Controllers MUST remain
thin and delegate business rules, database queries, and third-party API calls to dedicated model or
service modules rather than embedding them directly in route handlers.

*Rationale*: Strict MVC boundaries and Flask Blueprints keep feature domains decoupled, easy to
navigate, and independently testable as Sprint Board grows.

### II. Stateless Serverless & Managed Persistence

The application MUST execute statelessly to comply with Vercel Hobby (free) tier serverless
constraints: handlers MUST NOT rely on local filesystem writes, in-memory cross-request session
storage, or long-running background threads. All durable application data MUST be persisted in
PostgreSQL hosted on Supabase (free tier) using parameterized queries or an ORM with explicit schema
migrations and serverless-safe connection pooling. Request payloads, execution time, and database
connections MUST remain within Vercel Hobby and Supabase free-tier limits.

*Rationale*: Serverless runtimes scale across ephemeral instances; stateless request handling and
disciplined PostgreSQL usage prevent data loss and free-tier quota exhaustion.

### III. Security-First Authentication & External Integration

User authentication MUST use Google OAuth (Gmail identity) over HTTPS; the application MUST NOT
collect or store user passwords. All secrets and credentials—including Google OAuth keys, Flask
session signing keys, Supabase connection strings, and GitHub tokens—MUST be supplied via
environment variables and MUST NEVER be committed to version control. GitHub integration for user
stories MUST operate only on a repository explicitly designated by the authenticated user, validate
write permissions, and surface API or rate-limit errors clearly without silent data loss or
unintended overwrites.

*Rationale*: Managing user identities and writing to external GitHub repositories requires strict
credential isolation and explicit authorization boundaries.

### IV. Automated Testing & Coverage Floor (NON-NEGOTIABLE)

Automated tests MUST verify core business logic, MVC boundaries, authentication guards, user story
workflows, and GitHub synchronization logic (using mocked or faked external Google and GitHub APIs
in unit tests). Unit tests MUST achieve and maintain at least 75% code coverage across the
application codebase. Changes MUST NOT be merged or released if automated tests fail or if total
unit test coverage drops below 75%. Coverage is verified manually: before merging, the developer
MUST run the full test suite with coverage reporting locally and confirm that total coverage is at
least 75%. Automated CI enforcement is not required.

*Rationale*: Enforcing an automated test suite with a concrete 75% unit coverage floor prevents
regressions across MVC layers and external integration edges. Checking the floor manually keeps
tooling simple for a small free-tier project without weakening the floor itself.

### V. Simplicity, Explicit Contracts & Reliability

Design and implementation MUST adhere to YAGNI (You Aren't Gonna Need It): avoid speculative
abstractions, unnecessary services, or heavy dependencies that increase serverless cold-start latency
or bundle size. Database schemas, internal service interfaces, and generated GitHub user story
formats MUST be explicit and deterministic. Failures in database access, OAuth flows, or GitHub API
requests MUST be logged cleanly and reported to the user with actionable feedback rather than failing
silently.

*Rationale*: Minimal dependencies and explicit error handling maximize reliability within free-tier
hosting constraints.

## Technology Stack & Hosting Constraints

- **Language & Web Framework**: Python with Flask, structured via the Application Factory pattern
  and modular Flask Blueprints.
- **Architectural Pattern**: Model-View-Controller (MVC) separating Models, Views, and Blueprint
  Controllers.
- **Database**: PostgreSQL hosted on Supabase (free tier) with environment-configured credentials
  and version-controlled migrations.
- **Hosting Platform**: Vercel Hobby (free) tier serverless deployment; code and dependencies MUST
  remain compatible with Vercel's Python runtime limits.
- **Authentication**: Google OAuth 2.0 with Gmail accounts.
- **Core Product Integration**: User story authoring and synchronization to a user-designated GitHub
  repository via the GitHub API.
- **Testing & Coverage**: Automated Python test suite (e.g., `pytest` with coverage reporting)
  enforcing the >= 75% unit test coverage floor.

## Development Workflow & Quality Gates

- **Spec-Driven Delivery**: New features MUST pass through specification and planning checks to
  verify alignment with all Core Principles before implementation, following the Branching &
  Pull Request Strategy below.
- **Blueprint & MVC Discipline**: Every new route MUST belong to a scoped Flask Blueprint, maintain
  MVC separation, and avoid circular imports across Blueprints.
- **Pre-Merge Quality Gate**: Every change MUST pass the automated test suite, meet or exceed 75%
  unit test coverage, and verify that no secrets, `.env` files, or credentials are staged. These
  checks are performed manually by the developer before merging (running the test suite with
  coverage reporting locally); no CI pipeline is required to enforce them.
- **Complexity Justification**: Any new dependency, architectural exception, or change affecting
  Vercel Hobby or Supabase free-tier limits MUST be explicitly justified during planning and review.

### Branching & Pull Request Strategy

Every feature `NNN-name` MUST be delivered in three sequential phases. Each phase uses its own
branch and is merged into `main` through its own pull request before the next phase begins:

| Phase | Branch | Spec Kit commands | Contents | Review question |
|---|---|---|---|---|
| 1. Specification | `docs/NNN-name-spec` | `/speckit-specify`, `/speckit-clarify` | `spec.md`, `checklists/` | Are we building the right thing? |
| 2. Plan | `docs/NNN-name-plan` | `/speckit-plan`, `/speckit-tasks`, `/speckit-analyze` | `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, `tasks.md` | Is this the right design? |
| 3. Implementation | `feat/NNN-name` | `/speckit-implement`, `/speckit-converge` | Application code, tests, completed `tasks.md` | Is it built correctly and does it pass the quality gates? |

- **Branch from current `main`**: Each phase branch MUST be created from the latest `main` after
  the previous phase's pull request has merged. Phase branches MUST NOT be stacked on unmerged work.
- **Merged branches are closed**: Once a phase branch is merged, no further commits may be pushed to
  it, and it SHOULD be deleted. Follow-up changes MUST use a new branch and pull request.
- **No direct commits to `main`**: All changes to `main`, including constitution amendments, MUST
  arrive through a pull request.
- **Upstream changes flow back**: If implementation or planning reveals that an earlier phase is
  wrong, a small correction MAY be included in the current pull request when called out explicitly
  in its description; a change to requirements MUST go through a new specification pull request.
- **Merge commits**: Pull requests MUST be merged with a merge commit (not squash or rebase) so that
  history shows each phase and later branches do not carry duplicate commits.
- **Pull request description**: Each pull request MUST link the feature's `spec.md`, state which
  phase it covers, and for implementation pull requests report the test results and coverage.

## Governance

- **Supremacy**: This constitution supersedes all ad-hoc project conventions and shortcuts.
- **Amendment Procedure**: Any amendment MUST be documented with the proposed rule change, rationale,
  migration impact on existing plans or code, and an updated version and amendment date.
- **Versioning Policy**: This document follows Semantic Versioning (`MAJOR.MINOR.PATCH`):
  - `MAJOR`: Backward-incompatible governance changes, principle removals, or redefinitions of
    non-negotiable constraints.
  - `MINOR`: New principles or sections added, or materially expanded mandatory guidance.
  - `PATCH`: Clarifications, wording improvements, typo fixes, or non-semantic refinements.
- **Compliance Review**: All feature plans, task lists, and pull requests MUST verify compliance
  with MVC/Blueprint structure, stateless Vercel/Supabase operation, secret hygiene, and the 75%
  unit test coverage floor.

**Version**: 1.1.1 | **Ratified**: 2026-12-07 | **Last Amended**: 2026-12-21
