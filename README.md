# ContractorFlow — Simple Construction Management

A compact, multi-company construction workflow web app. It is intentionally kept simple: one dashboard and straightforward forms for the main day-to-day records.

## Included features
- Company registration, email verification, login and logout.
- Company-scoped users and role selection; owner can invite team members.
- Six roles: Owner/Admin, Operations Manager, Project Manager, Site Supervisor, Estimator and Finance.
- Project register with client, address, budget and dates.
- Task creation, assignment and status tracking.
- Daily site reports with weather, work completed, labour hours, materials, equipment and optional photo/PDF attachment.
- Change orders with amount and pending/approved/rejected status.
- Project expense records.
- Invoice register and payment recording, including partial-payment status.
- Dashboard summary and quick links.
- PostgreSQL support for Railway; SQLite fallback for local testing.

## Run locally
1. Install Python 3.11 or newer.
2. `cd backend`
3. `python -m venv .venv` and activate it.
4. `pip install -r requirements.txt`
5. Copy `.env.example` to `.env` and set a strong `SECRET_KEY`.
6. Run `uvicorn app:app --host 0.0.0.0 --port 8000`
7. Open `http://localhost:8000`.

## Railway deployment
- Deploy the `backend` directory (Dockerfile included).
- Add a Railway PostgreSQL service.
- Set `DATABASE_URL=${{Postgres.DATABASE_URL}}` (select the actual PostgreSQL service name in Railway's variable picker).
- Set `SECRET_KEY` to a long random secret and `APP_ENV=production`.
- Configure email delivery using `SMTP_HOST`, `SMTP_PORT` (usually `587`), `SMTP_USER`, `SMTP_PASSWORD`, and `SMTP_FROM`.
- Optional: set `UPLOAD_DIR` to a persistent volume mount path. Without a persistent volume, uploaded site attachments may be lost when the container is replaced.
- Visit `/health` to check service health.

## SMTP note
Registration requires email verification. In production, configure all five SMTP variables before accepting registrations. The app will not expose verification links in production logs or the browser when SMTP is missing. For local development only, a verification link is shown on the confirmation page if SMTP is not configured.

## Important scope and launch notes
This is a functional starter implementation, not a certified or fully production-hardened construction ERP. It does not yet include a customer-facing approval portal, legally binding e-signatures, payment-gateway processing, subscription billing, automated PDF invoice generation, password reset, MFA, advanced audit logs, granular permission configuration, or a full automated test suite. Change-order approval status is currently updated by authenticated company users, not by an external customer. Add these before selling it as a fully featured US commercial platform. Validate tax, lien-waiver, contract and state-specific requirements with qualified US professionals.

All money fields are stored as numeric floating-point values and displayed as USD for this simple starter. For production accounting, migrate monetary fields to fixed-precision decimal and define company currency, tax, rounding and audit rules.
