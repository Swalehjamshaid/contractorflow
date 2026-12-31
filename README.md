# ContractorFlow — Railway-ready web MVP with automatic database schema setup

## What is included
- Company registration, email verification, login and Argon2 password hashing
- Team invitations and role-based access checks
- Company-scoped customers, projects and field work records
- Evidence uploads with file checks and SHA-256 metadata
- Change-order drafts, submission, version/event history and secure customer decision links
- Invoice creation from approved change orders and payment recording
- Management summary reports
- PostgreSQL support for production and SQLite for local development
- Automatic database connection retry and SQLAlchemy table creation at application startup
- Additional database tables for vendors, contracts, cost lines, invoice items, payment allocations, tasks, disputes, notifications, subscriptions, usage and integration events
- Root-level Dockerfile and `railway.json` so Railway can build from the repository root using Docker rather than relying on Railpack auto-detection

## Deploy on Railway (recommended)
1. Extract this ZIP.
2. Push the **contents of the `contractorflow_full_web` folder** to the root of a GitHub repository. The root must contain `Dockerfile`, `railway.json`, `README.md`, and the `backend` folder.
3. In Railway, create a new service from that GitHub repository. In Settings, leave Root Directory blank (`/`) so Railway sees the root Dockerfile.
4. Add a PostgreSQL service to the same Railway project if you do not already have one. Do not delete any existing PostgreSQL service or volume containing data.
5. Open the ContractorFlow service → Variables. Add `DATABASE_URL` by selecting the PostgreSQL service's `DATABASE_URL` reference from Railway's variable picker. Do not paste database credentials into source code.
6. Add `SECRET_KEY` with a long random secret. Set `APP_ENV=production`.
7. Deploy. The container installs dependencies from `backend/requirements.txt`, copies the backend, and starts Uvicorn on Railway's `$PORT`.
8. Open `/health` on the generated public domain. A healthy response includes `"database":"connected"`.
9. Generate a public domain in Railway Networking.

### If you deploy with Root Directory set to `/backend`
The backend also contains its own Dockerfile. However, the recommended configuration for this ZIP is repository root (`/`) so Railway uses the root Dockerfile and `railway.json`.

## Automatic database creation
On application startup, the app retries the database connection (12 attempts by default) and runs SQLAlchemy `Base.metadata.create_all()`. On a new empty PostgreSQL database this creates all declared tables automatically. No manual SQL import is needed for a fresh database.

`create_all()` creates missing tables; it does **not** alter existing table columns or safely migrate a live older schema. For future schema changes, use reviewed Alembic migrations and take a database backup first. Do not delete the PostgreSQL service or volume to solve a deployment build error.

## Local development
From the `backend` directory:
```bash
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements.txt
# Windows PowerShell:
$env:DATABASE_URL = "sqlite:///./contractorflow.db"
$env:SECRET_KEY = "local-development-only-change-this-secret"
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000`.

## Build troubleshooting
- Confirm the GitHub repository root contains `Dockerfile` (not nested one directory deeper).
- In Railway Settings, set Root Directory to `/` or leave it blank.
- Ensure the deployment is using Dockerfile builder. `railway.json` requests this.
- If the build still fails, open the failed deployment → View details → Build Logs and share the first actual error line. The screenshot showing “Railpack failed to prepare the build” is only a summary and does not identify the underlying cause.
- If build succeeds but the app cannot connect, check that `DATABASE_URL` is set as a Railway service variable reference and that the PostgreSQL service is running.

## Important limitations
This is an expanded web MVP, not a complete or independently security-certified implementation of every item in the original specification. Native Android/iOS apps, offline encrypted sync, MFA, password reset, full rate-card/line-item UI, private object storage, malware scanning, qualified e-signatures, accounting integrations, subscription checkout, push notifications, exports and full automated acceptance/security tests remain future work. Evidence files currently use local `backend/uploads`; configure persistent storage or private object storage before production use. Configure SMTP before sending real verification/invitation emails. Use test data until security, privacy, backup/restore and operational reviews are complete.


## Required email verification setup

Real email verification is enforced: the app does not display verification tokens or activate accounts without email delivery. Before allowing registration, configure these Railway Variables on the backend service:

- `SMTP_HOST`
- `SMTP_PORT` (usually `587`)
- `SMTP_USER`
- `SMTP_PASSWORD`
- `SMTP_FROM` (a verified sender address)

If SMTP is missing or delivery fails, registration is stopped and no active account is created. Configure a real SMTP provider and verify the sender/domain before production use. Existing registered users should use **Sign in** rather than registering the same email again.

## Static styling

The FastAPI app explicitly mounts `/static`, and the responsive stylesheet is loaded by the shared page template. If a browser still shows unstyled HTML, check that `/static/style.css?v=11` returns HTTP 200 in the deployed service.
