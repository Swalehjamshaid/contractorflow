# ContractorFlow — expanded web MVP

This project implements a functional first web workflow based on the supplied specification:
- company signup, email verification, login and password hashing
- owner/admin employee invitations and role assignment
- company-scoped customers and projects
- field work records and evidence uploads
- change-order drafts, submission, version tracking and customer decision link
- invoice creation from approved change orders and payment recording
- management summary reports

## Run locally
Use Python 3.12. From `backend`:
`python -m venv .venv`
Activate the environment.
`pip install -r requirements.txt`
Set `DATABASE_URL=sqlite:///./contractorflow.db` for local testing and set a strong `SECRET_KEY`.
`uvicorn app:app --reload --host 127.0.0.1 --port 8000`
Open http://127.0.0.1:8000.

## Railway
1. Add Railway PostgreSQL.
2. Deploy the `backend` directory as the service (Dockerfile included).
3. Set `DATABASE_URL` to Railway's PostgreSQL reference.
4. Set `SECRET_KEY` to a secure random value.
5. Configure SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and SMTP_FROM.
6. Set APP_ENV=production and deploy.
7. Test `/health`, signup, email verification, login and a complete sample workflow.

## Role boundaries
Owner/Admin: company/team administration and all workflow modules.
Operations Manager / Project Manager: customer/project/work/CO operations and reports.
Site Supervisor: field work and evidence capture.
Estimator: work visibility and CO drafting/cost review.
Finance: invoices and payments.
Customer approver: transaction-specific decision link, no company account required.

## Important scope and production notes
This is an expanded web MVP, not a claim that every item in the 823-line specification is complete or production-certified. It does not yet include native Android/iOS apps, offline encrypted sync, MFA, password reset, full rate-card and line-item costing, partial CO line approvals, S3-compatible object storage, malware scanning, e-signature, accounting integrations, subscriptions, push notifications, CSV/XLSX/PDF exports, complete audit UI, or automated security/acceptance test suites.
Evidence uploads currently use the local `backend/uploads` directory. For Railway production, configure a persistent volume or replace this adapter with private S3-compatible storage before relying on uploaded files. Database is PostgreSQL in production; SQLite is for local smoke tests.
Customer approval links are random, transaction-specific tokens. Configure HTTPS, SMTP and a production secret before sending them externally. Approval identity is captured as the entered email; this is not a qualified e-signature service.
Do not use real customer information until independent security testing, backup/restore testing, privacy/legal review and operational monitoring are completed.
