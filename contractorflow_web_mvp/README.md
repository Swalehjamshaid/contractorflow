# ContractorFlow — Website MVP

This ZIP is a first web MVP based on the supplied ContractorFlow specification. It implements account registration, email verification, individual password login, company-scoped users, role-based access, team invitations, and basic task assignment/status tracking.

## Included roles
- Owner/Admin: creates company, invites users, assigns roles, creates tasks.
- Operations Manager / Project Manager: creates and assigns tasks.
- Site Supervisor / Estimator / Finance: sees company tasks; non-managers can update tasks assigned to them.

## Local run
1. Install Python 3.12.
2. `cd backend`
3. `python -m venv .venv`
4. Activate it, then `pip install -r requirements.txt`
5. Copy `.env.example` to `.env` and set a strong `SECRET_KEY`.
6. For local testing, `DATABASE_URL=sqlite:///./contractorflow.db` works.
7. `uvicorn app:app --reload --host 127.0.0.1 --port 8000`
8. Open http://127.0.0.1:8000

## Railway deployment
1. Push this folder/repository to GitHub.
2. In Railway, create a project and add PostgreSQL.
3. Deploy the `backend` folder as a service (Dockerfile is included).
4. Set `DATABASE_URL` using the Railway PostgreSQL variable reference.
5. Set `SECRET_KEY` to a cryptographically random value.
6. Configure SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and SMTP_FROM using an email provider. Email verification and invitations cannot be delivered until SMTP is configured.
7. Set APP_ENV=production, deploy, and test `/health` (add health route in next iteration if desired) and the full registration/login flow.

## Important limitations before public launch
- This is an MVP foundation, not the full ContractorFlow product. Projects, change orders, evidence uploads, approvals, invoicing, payment tracking, audit console, MFA, password reset, rate limiting, robust invitation resend, and automated tests still need to be added.
- Configure a real SMTP provider before inviting real users. When SMTP is absent, the app prints the verification URL to backend logs for development only; do not use that mode in production.
- Use HTTPS and a strong SECRET_KEY in production. Back up PostgreSQL and test tenant isolation before storing customer data.
- Initial company signup creates a new company and Owner/Admin. Additional users should be invited from the Owner/Admin dashboard so they join the same company.
- PostgreSQL is the source of truth in production; SQLite is only for local smoke testing.
