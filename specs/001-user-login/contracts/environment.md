# Contract: Environment Configuration

**Feature**: `001-user-login` | **Plan**: [../plan.md](../plan.md)

All settings and secrets come from environment variables (Principle III). For local development,
copy `.env.example` to `.env` (gitignored); on Vercel, set them in the project's Environment
Variables settings. `create_app()` refuses to start if a **required** variable is missing or empty,
and names the variable in the error.

| Variable | Required | Example | Purpose |
|---|---|---|---|
| `SECRET_KEY` | yes | 64 random hex characters | Signs the session cookie. Changing it logs everyone out |
| `DATABASE_URL` | yes | `postgresql+psycopg://postgres.<ref>:<pw>@aws-0-<region>.pooler.supabase.com:6543/postgres` | Supabase **transaction pooler** connection (R4) |
| `GOOGLE_CLIENT_ID` | yes | `123….apps.googleusercontent.com` | Google OAuth client |
| `GOOGLE_CLIENT_SECRET` | yes | `GOCSPX-…` | Google OAuth client secret |
| `PROJECT_LEAD_EMAILS` | no (default empty) | `lead@example.edu, Prof@Example.com` | Comma-separated emails that get Project Lead at login (FR-009). Whitespace is trimmed and case ignored. Only adds the role; removing an email revokes nothing |
| `ADMIN_EMAILS` | no (default empty) | `admin@example.com, Ops@Example.com` | Comma-separated emails that get Administrator at login (FR-011), parsed exactly like `PROJECT_LEAD_EMAILS`. Only adds the role; removing an email revokes nothing. Administrator can't be granted in-app |
| `SESSION_COOKIE_SECURE` | no (default `true`) | `false` | Set to `false` only for local plain-HTTP development |
| `LOG_LEVEL` | no (default `INFO`) | `DEBUG` | Python logging level |
| `INVITE_EMAIL_ADDRESS`, `INVITE_GOOGLE_CLIENT_ID`, `INVITE_GOOGLE_CLIENT_SECRET`, `INVITE_GOOGLE_REFRESH_TOKEN`, `APP_BASE_URL` | no (default empty) | — | Emailing invitations, added by feature 004. All five are needed, or emails are reported as not sent. See the [email contract](../../004-email-invites/contracts/email.md#settings) |
| `TEST_DATABASE_URL` | tests only | `postgresql+psycopg://postgres:postgres@localhost:5432/sprintboard_test` | Postgres used by `-m integration` tests |

## Google OAuth client setup

- Type: **Web application**.
- Authorized redirect URIs: `http://localhost:5000/auth/callback` (local) and
  `https://<vercel-domain>/auth/callback` (production).
- Scopes: `openid`, `email`, `profile`. The consent screen is set to **External** so any Google
  account, including Workspace and `.edu` accounts, can sign in (FR-001).
