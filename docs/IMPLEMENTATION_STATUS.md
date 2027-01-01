# ContractorFlow implementation status

## Included in this build
- Existing email registration, verification-code/token flow and login routes retained.
- Existing company-scoped projects, dashboard and project detail page retained.
- Task-level revenue, budget cost, actual cost and committed cost fields.
- Task profit calculation and project-level task financial totals.
- Project progress chart and per-task revenue-versus-actual-cost graph.
- Project task creation form with financial inputs.
- Project document upload, metadata storage, text extraction and Groq AI document review.
- Project-scoped deletion of document database records.

## Configure before production use
1. Set PostgreSQL `DATABASE_URL`.
2. Set a strong, private `SECRET_KEY`.
3. Keep Brevo email variables and verify the sender/domain.
4. Set a fresh `GROQ_API_KEY` in Railway Variables.
5. Configure persistent file storage; the default local upload directory is not durable on ephemeral containers.
6. Test registration, OTP expiry/resend/attempt limits, project isolation, upload limits, and backups in a staging deployment.

## Not claimed as complete
This is not yet a complete construction ERP. The 115-question preference questionnaire has not been answered. Full bid pipeline, detailed estimating assemblies, schedule dependencies, purchase orders, subcontractor compliance, field timecards, OCR for scans, accounting-grade cost allocation, customer approval portal and production-grade object storage still need dedicated implementation and testing.

## Project Line / Project 360° update (2027-01-01)
- Clicking a project card opens the project detail workspace, now with an interactive horizontal Project Line: contract giver → main contract → work packages/subvendors → project result.
- Authorized project managers/admins can add work packages with subcontractor name/contact, contract value, budget, actual cost, progress, status, dates and scope notes.
- Authorized users can update each work package's actual cost, progress and status.
- Project-line KPIs show line revenue, actual cost, total profit/loss and margin. If work packages exist, calculations use their contract values and actual costs. Otherwise, they fall back to task revenue/task actual cost, then project budget for revenue.
- Avoid double-counting: do not record the same cost in both a work package and task actual cost. The Project Line calculation uses work packages when present and does not add task costs to them.
- Work packages are company- and project-scoped and are included in project deletion.
- This is an operational job-cost view, not a tax/accounting ledger. Payment, retainage, overhead, tax and accrual accounting treatment require further dedicated ledger workflows.
- The implementation is based on the requirements available in the conversation and the existing ContractorFlow source. The complete answers to a separate 120-question questionnaire were not present in the source ZIP; this update should not be represented as independently verified coverage of 120 finalized answers.

## Verification performed for this package
- Import/application startup was checked in the available Python environment using a temporary test-only password-hashing shim because `pwdlib` was not installed in the execution environment.
- FastAPI TestClient smoke checks passed for login, dashboard rendering, project detail rendering, adding a work package/subcontractor, displaying the project-line profit calculation, and updating actual cost/progress.
- Test scenario: work-package contract value $50,000; actual cost $30,000; displayed profit $20,000. After updating actual cost to $35,000, displayed profit $15,000.
- This is not a full dependency-install test, live Brevo email test, live Groq API test, Railway PostgreSQL test, security penetration test, or complete acceptance test of all 120 questionnaire items.
