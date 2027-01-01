# ContractorFlow — Construction Project Management

A simple, responsive construction operations app for US general contractors and builders. It includes company registration, individual verified accounts, project and task management, daily site reports, change orders, expenses, invoices, payments, and Excel reporting.

## Railway deployment

1. Push the contents of this folder to your GitHub repository.
2. Deploy the repository on Railway and attach your PostgreSQL service.
3. Keep `DATABASE_URL` connected to your Railway PostgreSQL service.
4. Set the application variables below. Keep the actual credentials only in Railway Variables.

```env
APP_NAME=ContractorFlow
APP_ENV=production
PUBLIC_BASE_URL=https://YOUR-RAILWAY-DOMAIN
SECRET_KEY=GENERATE_A_NEW_RANDOM_SECRET
CURRENCY_CODE=USD
TIMEZONE_LABEL=America/New_York
EMAIL_PROVIDER=brevo_api
BREVO_API_KEY=YOUR_ACTIVE_BREVO_API_KEY
BREVO_API_URL=https://api.brevo.com/v3/smtp/email
EMAIL_FROM=ContractorFlow <YOUR_VERIFIED_BREVO_SENDER>
EMAIL_VERIFICATION_ENABLED=true
OTP_LENGTH=6
OTP_EXPIRE_MINUTES=10
OTP_RESEND_COOLDOWN_SECONDS=60
OTP_MAX_ATTEMPTS=5
OTP_MAX_RESENDS_PER_HOUR=5
```

Do not replace or remove the working Brevo integration. Use the same verified sender and active Brevo API key currently configured in your Railway service. The ZIP does not contain credentials.

## Database reset — destructive and manual

Normal startup does not delete data. To start with empty ContractorFlow tables, first take a Railway PostgreSQL backup and verify that `DATABASE_URL` points to the intended database. Then open a Railway shell for the application service and run:

```bash
CONFIRM_DATABASE_RESET=DELETE_ALL_CONTRACTORFLOW_DATA python reset_database.py
```

When prompted, type exactly `DELETE ALL CONTRACTORFLOW DATA`.

This permanently deletes rows from ContractorFlow tables: companies, users, projects, tasks, daily_reports, change_orders, invoices, payments, and expenses. The script does not drop unrelated PostgreSQL tables. Afterward, register the first company owner again. Never run this command against a production database unless you intentionally want all ContractorFlow records erased.

## Run locally

```bash
pip install -r requirements.txt
uvicorn app:app --reload
```

Open `http://127.0.0.1:8000`.

## Routes

- `/health` application health
- `/ready` database readiness
- `/register`, `/verify-email`, `/login` account flow
- `/dashboard` construction overview
- `/module/reports` daily site reports
- `/module/change-orders` scope changes and approvals
- `/module/expenses` project costs
- `/module/invoices` customer billing
- `/module/payments` payment records
- `/reports/excel` company Excel report

## Important limits

This release is a simple operational foundation, not a fully-featured enterprise construction suite. Estimating/bidding, Gantt scheduling, subcontractor contracts, RFIs, submittals, client portal, QuickBooks integration, and payment processing integrations are future development items.

## Project page fix (January 1, 2027)

The authenticated `GET /projects` page is now implemented and the Projects navigation points to it. Project creation remains `POST /projects`, validates the project name, non-negative budget and date order, commits the record, and redirects to `/projects?created=1`. Database failures are rolled back and logged with a traceback so the exact Railway database exception is visible in service logs. The Brevo email delivery implementation and configuration were not changed by this fix.


## Groq AI
See `README_GROQ_AI.md` for the Groq AI assistant, chatbot, Railway variables, and review-first workflow.


## Expanded construction workflows (January 2027)

This build adds the following first-release workflows while retaining the existing login, company scoping, Brevo verification, PostgreSQL storage, reports, payments and Groq AI assistant:

- Estimating and bidding: itemized USD estimate records, contingency calculation and draft/sent/accepted/declined status.
- Project schedule: dated activities, predecessors, assigned-to labels, progress/status updates and a proportional Gantt timeline.
- Subcontractors: trade partner directory, contacts, licence and insurance expiry fields, and active/inactive/on-hold status.
- Client portal: token-based read-only project page with recent site reports and change-order status; invitations use the configured email sender and can be revoked. Treat invitation URLs as bearer credentials.
- QuickBooks Online: Intuit OAuth connection, token refresh, and invoice creation using configured customer and service item IDs.
- AI review/apply: a permitted user can explicitly approve supported structured AI actions (estimate, task, expense, change order, schedule item). AI never applies changes without this separate user action.
- Groq context now includes schedules, estimates and subcontractors in addition to the existing project/finance/site data.

### Additional Railway variables for QuickBooks Online

Configure these only if QuickBooks is being enabled. Values are from your Intuit Developer app and QuickBooks company; do not guess IDs.

```env
QBO_CLIENT_ID=your_intuit_client_id
QBO_CLIENT_SECRET=your_intuit_client_secret
QBO_REDIRECT_URI=https://YOUR-RAILWAY-DOMAIN/quickbooks/callback
QBO_DEFAULT_CUSTOMER_ID=your_existing_quickbooks_customer_id
QBO_DEFAULT_ITEM_ID=your_existing_quickbooks_service_item_id
```

The redirect URI must exactly match the Intuit app configuration. The current invoice sync uses one configured default customer and service item; it is not a full customer/item mapping or two-way accounting sync. Test in the Intuit sandbox before production.

### Database safety

New tables are created additively. The existing schema repair routine adds missing columns without dropping existing tables or rows. Do not run the separate reset utility for this upgrade.

### Verification status

Python syntax and template parsing are checked locally. Live Railway, Brevo, Groq, Intuit OAuth, and QuickBooks accounting transactions still require end-to-end testing with your accounts.
