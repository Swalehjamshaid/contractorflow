# ContractorFlow — Project Operations Edition

ContractorFlow is an original construction operations workspace for small and medium US/Canadian contractors. Its product patterns are informed by publicly described workflows in successful construction platforms such as Procore (field productivity, drawings, daily logs, approvals and financial visibility), JobTread (job costing, vendor billing and connected job records), and Buildertrend (project communication and schedule coordination). This project does **not** copy their proprietary source code, branding, or exact interface.

## US market focus

This release is deliberately aimed first at small and midsize US general contractors, remodelers and specialty contractors. Published 2026 construction-software buyer research reports that estimating (72%) and project management (68%) are the most requested capabilities, with about three-quarters of buyers wanting both together. See `docs/PRODUCT_RESEARCH_NOTES.md` for sources and caveats.

The first commercial workflow is: **Estimate → BOQ → Customer Proposal → Project Workspace → Field Execution → Job Cost Visibility.** The goal is to make a small contractor productive without forcing them to learn a large, complicated enterprise ERP.

## What's included in this update

- A responsive, premium-style public landing page explaining the product.
- A desktop workspace with sidebar navigation and clear KPI cards.
- A project portfolio with clickable project cards.
- A dedicated project workspace at `/projects/{id}` showing:
  - project/customer/location and contract budget
  - task completion percentage
  - tasks and status
  - daily site reports
  - change orders and statuses
  - expenses
  - invoices, collections and outstanding balance
  - start and target completion dates
- Project deletion for owner/admin, operations manager and project manager roles. It requires typing the exact project name. Only that company's selected project and its linked tasks, reports, change orders, expenses, invoices and invoice payments are removed. Other projects are not touched.
- Existing email registration/verification, sign-in, team invitations, modules and Excel reporting are retained.
- Existing database is preserved. This update does not run a reset or delete any existing user or project data.

## Current implementation boundaries

This is an enhancement to the uploaded FastAPI/Jinja application, not a complete replacement with all features of Procore, JobTread or Buildertrend. The current data model does not yet provide full estimating/takeoff, drawing markup, RFIs/submittals, purchase orders, supplier catalog, timecards, customer portal, offline mobile capture, QuickBooks sync, or a fully automated Groq agent that can safely execute every business action. The universal Groq copilot is available across authenticated pages, but missing business modules still require their own data models and workflows, and all AI-assisted writes require explicit backend authorization and testing. Do not advertise those as live capabilities until implemented.

The current project progress is calculated from tasks marked `done`. Financial totals use the current app's existing fields; a production finance release should migrate monetary values from floating-point to `NUMERIC/DECIMAL`, add audit trails, payment allocation/reconciliation, and jurisdiction-specific tax configuration.

## Railway deployment

1. Back up the current Railway PostgreSQL database.
2. Replace the repository files with the contents of this ZIP.
3. Keep the existing `DATABASE_URL`, Brevo email variables and other valid secrets in Railway Variables. Never put API keys in GitHub or this ZIP.
4. Deploy the app and test sign-in, project listing, project detail, daily logs, change orders, expenses, invoices and payments.
5. Test project deletion only with a disposable test project first.

No database reset is performed by this release. The existing reset utility remains a separately controlled operation; do not run it unless you intentionally want to erase data.

## Validation performed

- Python syntax compilation for `app.py`.
- Jinja template compilation for the edited templates.
- ZIP archive integrity check.
- Live Railway deployment, Brevo email delivery, database migration and full browser interaction tests have not been performed in this environment.


## Project workspace enhancements (January 2027)

This build adds the following project-level capabilities:
- Click a project card from the dashboard to open its project workspace.
- Formal project-scoped estimates and BOQ: estimate number, revision/status, cost codes, material/labour/equipment/subcontractor line items, quantity, unit, unit cost and extended amount.
- Transparent contingency and overhead/profit markup calculations, plus a printable customer proposal (browser Print / Save as PDF).
- Draft estimate locking after status changes; create a new estimate revision instead of silently changing a sent/accepted quote.
- Task-level financial inputs: allocated revenue, budgeted cost, actual cost and committed cost.
- Task profit calculation: allocated revenue minus actual cost.
- Project progress doughnut graph and task revenue-versus-actual-cost bar graph.
- Project document upload for PDF, DOCX, TXT, CSV and Markdown files.
- Text extraction for text-based PDF/DOCX/TXT/CSV/MD documents and AI review through the shared Groq chat-completions gateway.
- A universal Groq AI assistant on every authenticated page, with current-page context and tenant-checked project context for project questions.
- One configured Groq model (`GROQ_MODEL`) powers the universal assistant and document intelligence; no second model provider is required.
- Document review summaries are stored against the project; original files are retained in the uploads directory.
- Project deletion removes linked document database records as well as the existing project records.

### Railway variables
Keep your existing PostgreSQL and Brevo verification configuration. For AI document review, set:
- `GROQ_API_KEY` — enter a newly rotated key privately in Railway Variables.
- `GROQ_MODEL` — optional; defaults to `openai/gpt-oss-120b`.
- `UPLOAD_DIR` — optional; defaults to the app's local `uploads` directory.

Do not commit API keys, passwords, OAuth tokens or `SECRET_KEY` to this repository.

### Important limitations
- All in-app AI assistance requires `GROQ_API_KEY` and `GROQ_MODEL`. The floating Groq AI assistant is available throughout authenticated pages and can help with estimating, BOQ, proposals, project management, tasks, procurement registers, workforce entries, daily logs, expenses, invoices, payments, documents, reporting and troubleshooting. Project context is loaded only after checking that the signed-in user belongs to the project company.
- Scanned-image OCR is not included in this build; scanned PDFs and images need OCR before their text can be analysed.
- AI summaries are assistance, not legal advice or financial approval. A person must verify extracted values and approve invoices/contracts.
- The task-profit view uses revenue and costs entered by a user. It is not a complete accounting ledger and does not automatically allocate project overhead, taxes, retainage, payments or shared costs.
- Uploaded files are stored on the app filesystem by default. Railway container filesystems may be ephemeral; configure persistent storage or an S3-compatible object store before relying on long-term document retention.
- The 115-question requirements list has not been answered by the user. This package implements the core project workspace, task profitability, graphs and document review enhancements on top of the existing app; it should not be represented as a fully completed implementation of every possible construction workflow in the questionnaire.

### Project Line / Project 360°
Open a project from the dashboard to view its horizontal linked project line. Project managers, operations managers and owners/admins can add work packages and subcontractors, record contract/budget/actual amounts, set progress and status, and update actual costs as work advances. The Project Line calculates revenue, actual cost, profit/loss and margin. When work packages are present, the project-line calculation uses those package figures; avoid entering the same costs again in task actual-cost fields. This is an operational estimate, not a formal accounting ledger.

## Project-first workspace update

This update keeps the existing company dashboard and global modules, while adding project-scoped entry points inside each selected project. Open a project from the Projects list and use the workspace navigation to add daily logs, change orders, expenses, invoices and payments against that exact project. Payment forms only offer invoices belonging to the selected project, and the server verifies company/project ownership before saving.

The project detail template also handles common legacy NULL values more defensively. No database reset is required. Existing tables and records are retained; no destructive migration is included.

Run `python tests_project_workspace.py` after installing `requirements.txt` to smoke-test the project-specific create flows against a disposable SQLite database. This test does not contact Brevo, Groq, or the live Railway database.


## Enterprise project controls (project-scoped)

Open a project and choose **Project controls** to manage milestones, risk register,
RFIs, inspections, punch-list items and a project activity trail. These records are
scoped by both company and project. New tables are additive; existing tables and
records are not dropped. The controls page is served at `/projects/{project_id}/controls`.

The new controls are operational foundations, not a claim of complete enterprise
workflow automation. Approval routing, schedule dependency/Gantt engine, e-signature,
push notifications, SSO, and external accounting integrations require separate
provider/configuration work and acceptance testing.

## Project-first release additions

The primary application navigation now directs users to the company overview and project list. Project transactions are entered from the selected project's workspace rather than through separate global entry screens. Existing legacy module routes remain in the code for compatibility, but are no longer presented as the primary navigation path.

New project-scoped registers included in this release:
- **Estimates & BOQ register:** line item, CSI/category, quantity, unit, unit cost, reference and calculated line amount.
- **Materials & procurement register:** item, supplier, PO/reference, quantity, unit cost, delivery date and procurement status.
- **Workforce register:** worker, trade, subcontractor/employer, hours, hourly rate, work date and submission status.
- Existing project-scoped tasks, work packages, daily logs, change orders, expenses, invoices, payments, documents, milestones, risks, RFIs, inspections and punch-list controls remain.

These added registers are practical project-entry workflows. They are not yet a full US tax ledger, certified payroll product, inventory valuation engine, integrated purchase-order approval system or accounting-grade estimate/BOQ takeoff engine. The workforce register is not payroll. Keep a qualified accounting/payroll provider in the loop for statutory processing.

## Database safety

- The new `project_entries` table is created additively through SQLAlchemy metadata creation.
- Existing tables and rows are not dropped or truncated by application startup.
- The destructive reset utility has been removed from this distribution to reduce accidental production data loss.
- The existing legacy `project_documents.company_id` text/integer mismatch is handled in the project-document listing query using an explicit text cast, so numeric legacy values can be compared without changing the live column type. Validate this against a production backup before rollout; do not blindly alter the live column while foreign keys or legacy data types are unknown.
- Always take a Railway PostgreSQL backup before deploying and test on a staging database first.

## Railway environment variables

See `RAILWAY_VARIABLES.example` for a safe variable-name template. Add real credentials only in Railway -> service -> Variables. The API keys previously shared in chat must be revoked/rotated and replaced with fresh values. Do not put secrets in GitHub, this ZIP, Docker images, logs or screenshots.

The database variable should remain a Railway reference, for example `${{Postgres.DATABASE_URL}}`, configured directly in Railway Variables.

## Railway static outbound IP and Brevo allowlisting

See `RAILWAY_STATIC_OUTBOUND_IP_SETUP.md`. Railway's current Static Outbound IP feature is Pro-only and assigns three stable outbound IPv4 addresses per service, not one. Allowlist all three in Brevo. They remain stable across redeploys while the service remains in the same region, but change if the region changes. They are outbound-only and may be shared with other Railway customers; they are not guaranteed to be dedicated. If one exclusive IP is contractually required, use a separately contracted dedicated egress gateway.

Keep ContractorFlow in the Southeast Asia region after enabling and allowlisting its static outbound addresses. Railway static outbound IPs do not replace the Railway public domain or provide a fixed inbound IP.

## Verification scope for this package

The archive is a code update prepared from the uploaded ZIP. It has not been deployed to your Railway account, cannot enable Railway Pro networking on your behalf, cannot reveal or assign Railway's outbound IPs, and has not been tested against your live PostgreSQL database, Brevo account or Groq account. Follow the static IP setup guide and perform the acceptance checks after deployment.


## New estimate workflow

Inside a project, open **Estimates, BOQ & customer proposals**. Create an estimate, add cost-coded lines for materials/labour/equipment/subcontractors, set contingency and markup, then print or save the proposal as PDF. Update status as it moves from draft to sent/accepted/declined. An accepted estimate is locked; create a separate estimate revision for changes. Sales/use tax is not calculated automatically.

## Test commands

After installing `requirements.txt`, run these scripts against disposable local SQLite databases only (never production):

```bash
python tests_project_workspace.py
python tests_estimates.py
python tests_all_links.py
python tests_enterprise_controls.py
python tests_project_line_smoke.py
```


## Universal Groq AI assistant

Every authenticated page includes a floating **Groq AI Assistant**. It sends the current page path, signed-in user's role, and (when inside a project) a limited project snapshot to the single configured Groq model. It can explain workflows, analyse supplied project facts, draft text, identify risks and suggest next steps across the app. It does not execute database writes, approve records, issue invoices, send email, record payments or override permissions. Those actions remain in the existing validated backend forms and routes. AI responses are advisory and must be reviewed. The assistant endpoint is `/api/v1/ai/assistant`.

Set `GROQ_API_KEY` and `GROQ_MODEL=openai/gpt-oss-120b` in Railway Variables. Do not commit the key. Groq usage and model availability are subject to the provider's current terms and quotas.


## AI project delivery planner update (2027-01-02)
See `AI_PROJECT_DELIVERY_PLANNER_UPDATE.md` for the expanded Groq interview, timeline, cost and vendor-trade planning workflow and its production limitations.

The **AI Project 360 control tower** analyses current project-scoped records and saves a review covering schedule, costs, procurement, workforce, risks, cash flow and next actions. See `AI_PROJECT_DELIVERY_PLANNER_UPDATE.md`.
