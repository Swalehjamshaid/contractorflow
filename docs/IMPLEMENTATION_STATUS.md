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

## US demand-led estimating release (2027-01-02)

### Added in this package
- Formal project-scoped estimates with estimate numbers, titles, status, validity date, assumptions and exclusions.
- Detailed BOQ lines for materials, labour, equipment, subcontractors and other costs.
- Cost code, quantity, unit, unit cost and extended amount on each line.
- Decimal database columns for new estimate quantities and unit costs.
- Transparent estimate summary: direct cost, contingency, overhead/profit markup and proposal total.
- Printable customer proposal page with browser Print / Save as PDF.
- Estimate status workflow: draft, sent, accepted, declined and superseded.
- Draft locking: line items cannot be changed after an estimate is sent/accepted; create a new estimate revision instead.
- Company and project authorization checks on all new estimate routes.
- Additive `project_estimates` and `estimate_lines` tables; no existing tables or records are dropped.

### Important limitations
- This is a first usable estimating/proposal workflow, not a complete estimating takeoff engine. No automatic drawing takeoff, supplier live-price feed, labour productivity database or regional cost database is included.
- Sales/use tax is not automatically calculated. Configure taxability and state/local rates only after validating jurisdiction-specific rules.
- Accepting an estimate does not automatically overwrite the project contract value, create an invoice or post accounting entries.
- Existing legacy estimate register entries remain visible; new formal estimates use the new versioned estimate tables.
- Estimate totals are operational proposal calculations, not certified accounting or tax statements.

### Test results in the build environment
- Project workspace smoke test: passed.
- Formal estimate creation and BOQ line tests: passed.
- Contingency/markup arithmetic test: passed.
- Printable proposal route: passed.
- Accepted-estimate edit lock: passed.
- Cross-company project access check: passed.
- Full Railway/PostgreSQL, live Brevo, live Groq and production deployment tests: not performed.
