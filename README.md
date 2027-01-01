# ContractorFlow — Construction Operations Workspace

A responsive browser-based construction operations starter for US and Canadian specialty and general contractors. It focuses on the commercial workflows contractors repeatedly need to manage: project visibility, field execution, subcontractors, materials, evidence, change orders, billing and collections.

## What is in this build

- **Project command centre:** task progress, completed work, vendor costs, customer invoicing, collections and project snapshots.
- **AI Construction Copilot (Groq):** project-aware drafting and analysis for project health, estimate/scope gaps, schedule recovery, change-order narratives, daily reports, procurement, cash flow, safety meeting drafts and closeout.
- **Projects & contracts:** customer, location, country, state/province, project type, currency, contract value and dates.
- **Vendors & subcontractors:** trade, contact, agreed amount, payment terms and schedule.
- **Task allocation:** work packages, responsible people, trade, budget, dates and progress.
- **Materials & deliveries:** purchase and receipt tracking.
- **Site snapshots & evidence:** upload photos/files and review evidence.
- **Change orders:** change register and status tracking.
- **Bills, invoices & payments:** record project costs, customer invoices and collection.
- **Inspections & approvals:** track project approvals and inspection records.
- **Reports & exports:** operational data exports.
- **Email verification:** Brevo API configuration is retained.

## Important product boundary

This is a functional MVP/starter, not a production-certified construction SaaS. It is designed around common contractor pain points, but no claim is made that every US contractor wants the same features or that market demand is guaranteed. Validate the workflow with pilot contractors before commercial launch.

The current app uses Streamlit for the web interface and SQLAlchemy for persistence. It is browser-accessible on desktop and mobile, but it is not a native Android/iOS app. Some advanced capabilities remain roadmap items: full role-based access control, hardened multi-tenant isolation, secure customer approval links/e-signatures, complete change-order version history, QuickBooks integration, offline mobile capture, private object storage, advanced OCR, and automated jurisdiction-specific compliance.

## Railway deployment

1. Create or select a Railway project and attach a PostgreSQL service.
2. Deploy this folder as the app service.
3. Add the variables below in Railway. Keep the existing Brevo provider and variable names.
4. Deploy and open the generated public domain.
5. Register an account and verify its email using the configured Brevo sender.

### Railway variables

```env
DATABASE_URL=${{Postgres.DATABASE_URL}}
EMAIL_PROVIDER=brevo_api
BREVO_API_URL=https://api.brevo.com/v3/smtp/email
EMAIL_FROM=ContractorFlow <your-verified-sender@example.com>
BREVO_API_KEY=
EMAIL_VERIFICATION_ENABLED=true
OTP_LENGTH=6
OTP_EXPIRE_MINUTES=10
OTP_RESEND_COOLDOWN_SECONDS=60
OTP_MAX_ATTEMPTS=5
GROQ_MODEL=openai/gpt-oss-120b
GROQ_API_KEY=
```

Enter fresh secret values directly in Railway Variables. Do not commit secrets or paste them into source control. Previously exposed API keys should be revoked and rotated.

## Database reset — destructive

`reset_database.py` drops only the named ContractorFlow-owned tables in the configured PostgreSQL database, then executes `schema.sql`. It does not delete the Railway PostgreSQL service. It will permanently delete the records in those tables.

Before running it:

1. Create and verify a database backup.
2. Confirm `DATABASE_URL` points to the intended database/environment.
3. Run the reset as a one-time release/command, not on every web-app startup.
4. Set both exact confirmation variables for that one run:

```env
ALLOW_DESTRUCTIVE_DB_RESET=true
RESET_DATABASE_CONFIRM=I UNDERSTAND THIS DELETES ALL CONTRACTORFLOW DATA
```

5. Run `python reset_database.py` once.
6. Immediately remove both reset variables from Railway.
7. Deploy/restart the app and check its health and database connection.

Do not run this against a database containing records you need. The reset does not remove unrelated tables, and it does not delete uploaded files from the service filesystem.

## Local run

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

For local development, the app can use SQLite when `DATABASE_URL` is unset. Railway should use PostgreSQL.

## AI safety controls

Groq is used to generate advisory drafts and analyses. The model must not calculate authoritative financial totals, invent quantities/rates/approvals/payments, certify work, approve change orders, issue invoices, record payments or give definitive legal/tax/engineering advice. Human review is required. Verify all AI-generated output against project documents and qualified local professionals.

## Current deployment validation

The Python source has been syntax-compiled and the ZIP archive integrity checked. No live Railway deployment, live Brevo delivery, live Groq request, or destructive database reset has been executed as part of packaging.

## Update included in this revision

- Reworked the unauthenticated landing/onboarding view into a responsive split-screen workspace entry page, with a construction workflow story panel and clearly separated account creation and account access panels.
- Removed the duplicate large hero banner from the registration screen; the main hero now appears after successful sign-in.
- Added a visible **Resend verification code** action with a configurable resend cooldown.
- Enforced the configured OTP attempt limit in the verification screen and reset attempts after successful verification or resend.
- Prevented an account from being created when Brevo reports that the verification email could not be sent.
- Added basic email-format validation and safer handling of malformed stored password hashes during sign-in.
- Kept the existing ContractorFlow workspace routes and database table names intact to avoid changing the existing application flow.

### Verification notes

The updated `app.py` and `reset_database.py` pass Python syntax compilation. This environment does not have Streamlit installed, so a full browser render was not run. Re-test the sign-up, resend, verify and sign-in flow on a Railway staging deployment before replacing a live production deployment.


## Complete Railway PostgreSQL reset (DESTRUCTIVE)

This is an optional one-time operation. It drops and recreates the entire PostgreSQL `public` schema. **Every table and every record in that schema will be deleted**, including users, companies, projects, vendors, tasks, evidence references, invoices, payments, and any unrelated objects stored in `public`. This cannot be undone. It does not delete the Railway PostgreSQL service itself.

1. Confirm this PostgreSQL service is dedicated to ContractorFlow, not shared with another app.
2. Take an external backup if there is any chance you may need old records.
3. In Railway Variables, set `ALLOW_DESTRUCTIVE_DB_RESET=true` and `RESET_DATABASE_CONFIRM=ERASE ALL RAILWAY DATA`.
4. Run `python reset_database.py` once in the service shell / one-off command using the same `DATABASE_URL`. The script recreates the schema from `schema.sql`.
5. Immediately remove both reset variables from Railway. Never leave them enabled for normal deployments.
6. Restart/deploy the app and verify `/` and the database-backed registration flow.

Do not run this command on a shared PostgreSQL database. The application startup also creates missing tables, but it does not perform destructive resets.
