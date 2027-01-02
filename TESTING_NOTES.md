# ContractorFlow testing notes

## Smoke-tested in this build
- Login with an already verified test account.
- Dashboard and project page render.
- Add a project work package/subcontractor.
- Project-line revenue, actual cost, profit/loss and margin render.
- Update a work package's actual cost, progress and status.

## Important test limitation
The available execution environment did not have `pwdlib` installed. The smoke test used a temporary test-only shim for password hashing; this shim is not part of the application or ZIP. Install the pinned requirements in a clean environment before deployment.

## Not certified as complete
The complete 120-question questionnaire answers were not supplied as a finalized answer set. The app is not certified as implementing every requirement. In particular, full immutable change-order versioning, secure customer approval portal, production object storage, OCR, full RBAC/tenant DB policies, offline mobile sync, accounting ledger/reconciliation, MFA, subscription billing, and full native mobile apps require additional implementation and acceptance testing.

## Before production
1. Configure Railway PostgreSQL `DATABASE_URL`.
2. Set a fresh strong `SECRET_KEY` in Railway Variables.
3. Configure Brevo with a fresh API key and a verified sender; never put secrets in source code.
4. Configure durable private object storage for uploaded documents; local container storage may be ephemeral.
5. Set a fresh `GROQ_API_KEY` if AI document summaries are required.
6. Run migrations/backup procedures in staging and test company isolation before real customer data is used.

## Navigation and module route repair (2027-01-01)

Added authenticated GET pages and POST handlers for Daily Logs, Change Orders, Expenses, Invoices, and Payments. Added change-order status update and owner-only team invitation endpoints. Each project-linked write validates that the selected project belongs to the signed-in company; invoice/payment and change-order records are also company-scoped. Payments are rejected when they exceed the remaining invoice balance. Team invitations use the configured email provider (Brevo API when EMAIL_PROVIDER=brevo_api).

Local disposable SQLite/TestClient smoke test: `python tests_all_links.py` passed for dashboard, project detail, all five module pages, creation of daily report/change order/expense/invoice/payment, change-order status update, and invitation route (email sender mocked). Real Brevo delivery, Railway PostgreSQL, and production deployment were not tested.
