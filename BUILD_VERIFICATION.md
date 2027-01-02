# ContractorFlow build verification – 2027-01-02

## Product focus

First release is positioned for small and midsize US general contractors, remodelers and specialty contractors. Research reviewed for the product decision is summarized in `docs/PRODUCT_RESEARCH_NOTES.md`.

The core workflow is estimate → BOQ → printable proposal → project workspace → field execution → job-cost visibility.

## Implemented and tested in this package

- Existing FastAPI/Jinja app retained.
- Existing project-first workspace and company-scoped records retained.
- Formal project estimates with decimal quantity and unit-cost fields.
- Cost-coded BOQ lines for materials, labour, equipment, subcontractors and other.
- Contingency and markup calculation.
- Printable customer proposal with browser print / save to PDF.
- Estimate statuses and lock on non-draft estimates.
- Project/company authorization on estimate routes.
- Additive creation of two new tables; no destructive database migration.

## Local test results

The following disposable SQLite test scripts passed:

- `tests_project_workspace.py`
- `tests_estimates.py`
- `tests_all_links.py`
- `tests_enterprise_controls.py`
- `tests_project_line_smoke.py`

`python -m py_compile app.py config.py` passed.

The execution environment did not have the production `pwdlib` dependency installed, so local tests used a temporary test-only password hashing shim outside the ZIP. The production `requirements.txt` continues to install `pwdlib[argon2]`. The shim is not included in the ZIP and must never be used in production.

## Not tested / not claimed

- No deployment was made to the user's Railway account.
- No connection was made to the user's production PostgreSQL database.
- Live Brevo OTP delivery and Groq API calls were not tested.
- No security penetration test or independent compliance audit was performed.
- The application is not a complete accounting ERP, payroll system, tax engine, drawing takeoff tool or certified compliance platform.
- Production object storage for uploads must be configured; Railway container local disk may be ephemeral.

## Deployment safety

Back up Railway PostgreSQL and test on staging first. Review `docs/ESTIMATE_SCHEMA_ROLLOUT.md`. Keep API keys and `SECRET_KEY` only in private Railway Variables. Rotate any credentials previously shared in chat.

## Universal Groq AI coverage update (2027-01-02)

- Added one shared Groq chat-completions gateway configured by `GROQ_MODEL` and `GROQ_API_KEY`.
- Added an authenticated floating Groq assistant to every page using the authenticated base layout.
- Added `/api/v1/ai/assistant` with signed-in user validation and project-company access validation.
- Added tenant-scoped project context for tasks, project register entries, estimates, expenses, invoices, payments, change orders and recent daily reports.
- Routed document review through the same shared Groq gateway.
- AI is advisory: it cannot claim to have written/approved/paid/deleted records. Existing backend workflows remain responsible for authorized mutations and financial source-of-truth calculations.
- Static Groq integration checks: 4 passed.
- Python syntax compilation: passed.
- Jinja template parsing: passed.
- Existing selected application tests: 4 passed using a temporary test-only `pwdlib` shim because `pwdlib` is not installed in this build environment. The shim is not included in the ZIP; production uses the declared `pwdlib[argon2]` dependency from `requirements.txt`.
- Live Groq API, Railway, Brevo and production PostgreSQL checks were not possible here.
