# Architecture and implementation status

This ZIP upgrades the supplied FastAPI/Jinja ContractorFlow application. Existing project, task, daily report, change-order, expense, invoice, payment, team and Excel report screens are retained.

## Included in this package
- FastAPI application and server-rendered responsive web UI.
- PostgreSQL/SQLAlchemy persistence.
- Six-digit email OTP registration and verification.
- OTP resend throttling, expiry, attempt limits and hashed code storage.
- JSON registration, verification and resend endpoints under `/api/v1/auth`.
- Company-scoped existing business queries and Excel export.
- Railway Docker deployment files.

## Not represented as completed
The supplied source is not a Next.js/TypeScript application or a React Native/Expo application. This package does not claim to deliver the full enterprise specification's customer portal, immutable change-order version engine, e-signatures, S3 storage, malware scanning, Redis workers, subscription billing, QuickBooks/Xero, AI extraction, MFA, offline sync, or full Alembic migration history. These require separate implementation and testing phases. The mobile directory and Next.js front end should be added as separate services when those clients are built.


## Project-first UX and US contractor workflow additions

The project detail workspace is the primary transaction-entry route. Estimate/BOQ, procurement/material, and workforce/time entries are recorded in a new additive `project_entries` register scoped by `company_id` and `project_id`. These are starter operational registers, not a complete accounting, payroll, inventory or statutory compliance engine. See the root README and Railway setup guides for limitations and deployment instructions.
