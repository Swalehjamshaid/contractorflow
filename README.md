# ContractorFlow — Project Operations Edition

ContractorFlow is an original construction operations workspace for small and medium US/Canadian contractors. Its product patterns are informed by publicly described workflows in successful construction platforms such as Procore (field productivity, drawings, daily logs, approvals and financial visibility), JobTread (job costing, vendor billing and connected job records), and Buildertrend (project communication and schedule coordination). This project does **not** copy their proprietary source code, branding, or exact interface.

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

This is an enhancement to the uploaded FastAPI/Jinja application, not a complete replacement with all features of Procore, JobTread or Buildertrend. The current data model does not yet provide full estimating/takeoff, drawing markup, RFIs/submittals, purchase orders, supplier catalog, timecards, customer portal, offline mobile capture, QuickBooks sync, or a production Groq AI Copilot. Those require additional data models, workflows, integration credentials and testing. Do not advertise those as live capabilities until implemented.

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
- Task-level financial inputs: allocated revenue, budgeted cost, actual cost and committed cost.
- Task profit calculation: allocated revenue minus actual cost.
- Project progress doughnut graph and task revenue-versus-actual-cost bar graph.
- Project document upload for PDF, DOCX, TXT, CSV and Markdown files.
- Text extraction for text-based PDF/DOCX/TXT/CSV/MD documents and AI review through the Groq chat-completions API.
- Document review summaries are stored against the project; original files are retained in the uploads directory.
- Project deletion removes linked document database records as well as the existing project records.

### Railway variables
Keep your existing PostgreSQL and Brevo verification configuration. For AI document review, set:
- `GROQ_API_KEY` — enter a newly rotated key privately in Railway Variables.
- `GROQ_MODEL` — optional; defaults to `openai/gpt-oss-120b`.
- `UPLOAD_DIR` — optional; defaults to the app's local `uploads` directory.

Do not commit API keys, passwords, OAuth tokens or `SECRET_KEY` to this repository.

### Important limitations
- AI document review requires `GROQ_API_KEY` and extracted text. Scanned-image OCR is not included in this build; scanned PDFs and images need OCR before their text can be analysed.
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
