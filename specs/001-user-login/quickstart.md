# Quickstart & Validation: User Login & Role Visibility

**Feature**: `001-user-login` | **Plan**: [plan.md](./plan.md)

This guide shows how to run the feature and check, end to end, that it meets the spec. Routes and
configuration are defined in [contracts/](./contracts/), and the schema in
[data-model.md](./data-model.md).

## Prerequisites

- Python 3.12, `git`
- A Supabase project (free tier) and its **transaction pooler** connection string, or a local
  Postgres for development
- A Google Cloud OAuth client (see [contracts/environment.md](./contracts/environment.md))
- Three Google accounts for manual checks: **A** (listed in `PROJECT_LEAD_EMAILS`), **B** (not
  listed anywhere) and **C** (listed in `ADMIN_EMAILS` only). Keep their real addresses
  out of the repository; they go only in `.env` and the Vercel settings

## Setup

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env            # fill in the values; see contracts/environment.md
flask --app app db upgrade      # apply migrations to DATABASE_URL
```

## Pre-merge checks (run manually before merging; constitution v1.1.1)

```bash
pytest                          # unit tests; fails if coverage is below 75%
pytest -m integration           # optional: migrations and constraints on real Postgres (TEST_DATABASE_URL)
git status --porcelain | grep -E '\.env$' && echo "SECRET FILE STAGED" || true   # must print nothing
```

**Expected**: all tests pass and the coverage report shows **≥ 75%** in total.

## Run locally

```bash
SESSION_COOKIE_SECURE=false flask --app app run --debug    # http://localhost:5000
```

## Manual validation scenarios

| # | Steps | Expected result | Covers |
|---|---|---|---|
| 1 | Visit `/` without logging in | Redirected to `/login` | Edge: unauthenticated access |
| 2 | Log in as **B** (first time) | Landing page shows B's name and the role **Developer** only | US1-1, US3-1, FR-004, FR-006 |
| 3 | Log out, then log in as **B** again | Same user and roles; no duplicate row in `users` | US1-2, FR-002, SC-004 |
| 4 | Log in as **A** (first time) | Landing page shows **Developer** and **Project Lead**, plus a "Grant Project Lead" link | US2-2, FR-009, SC-002 |
| 5 | As **A**, open `/roles/grant` and submit B's email (any letter case) | "Granted" message; a `role_assignments` row with `granted_via='granted'` and `granted_by_user_id=A` | FR-010 |
| 6 | As **A**, submit B's email again | "Already has the role"; no new row | Edge: grant to an existing Project Lead |
| 7 | As **A**, submit an email that has never logged in | "User must log in once first"; no change | Edge: grant to an unknown user |
| 8 | While **B** is still logged in from step 3, reload `/` | B still sees only **Developer** (roles cached) | FR-003 clarification |
| 9 | B logs out and back in | B now sees **Developer** and **Project Lead** | FR-003, Edge: grantee logged in |
| 10 | As a Developer-only user, open `/roles/grant` directly | `403` "you don't have access" page | FR-010 access rule |
| 11 | On the Google consent screen, click **Cancel** | Back on `/login` with a "sign-in cancelled" message; no session | Edge: sign-in cancelled |
| 12 | In the DB, delete all of B's `role_assignments`, then log in as B | Login denied with a "no role" message; no session | US3-2, SC-003 |
| 13 | Visit `/login` while logged in | Redirected to `/` | Edge: already logged in |
| 14 | Set the session `login_at` to more than 7 days ago (automated test with a frozen clock) and request `/` | Redirected to `/login` with "session expired" | FR-007 |
| 15 | Log in as **C** (first time) | Landing page shows **Developer** and **Administrator**; no "Grant Project Lead" link; a `role_assignments` row for `admin` with `granted_via='admin_list'` | FR-011, US2-2, SC-002 |
| 16 | As **C**, open `/roles/grant` directly | `403` "you don't have access" page (Administrator alone can't grant, and nothing in the app grants Administrator) | FR-010, FR-011 |
| 17 | Remove C's email from `ADMIN_EMAILS`, restart the app, then C logs out and back in | C still sees **Developer** and **Administrator** (the list never revokes) | FR-011, Edge: email removed from a configured role list |

SC-001 (login plus seeing roles in under 30 s) is checked by timing scenario 2 by hand. The app's
own work, apart from time spent on Google, should take well under 1 s.

## Deploy check (Vercel Preview)

1. Set all required variables from [contracts/environment.md](./contracts/environment.md) in Vercel
   for the Preview environment, and add the preview domain's `/auth/callback` to the Google client.
2. Push the branch; open the preview URL and repeat scenarios 2, 4, 11 and 15.
3. **Expected**: the same results as locally. Vercel function logs show login events with reason
   codes and no tokens or secrets.
