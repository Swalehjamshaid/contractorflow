# ContractorFlow implementation status

This archive is a deployable **web MVP / pilot foundation**, not a completed production SaaS release. It is deliberately labelled this way because the full product specification includes mobile apps, offline sync, advanced commercial controls, AI, integrations, subscriptions and operational assurance that require further implementation and testing.

## Implemented in this web MVP

- Responsive browser pages with shared visual styling.
- Company registration flow, password hashing, email verification token and SMTP delivery enforcement.
- Login/session handling and role checks for the implemented roles.
- Company-scoped customer and project records.
- Field work records and evidence upload metadata.
- Change-order creation, submission, customer decision flow and event history.
- Invoice and payment recording for the implemented workflow.
- Basic management reports.
- SQLAlchemy models and automatic creation of missing tables at application startup.
- PostgreSQL connection through `DATABASE_URL`; SQLite is intended for local development only.
- Railway Dockerfile and health endpoint.

## Database entities currently modelled

`companies`, `users`, `customers`, `projects`, `work_records`, `evidence`, `change_orders`, `co_events`, `invoices`, `payments`, `audit_events`, `vendors`, `contracts`, `cost_lines`, `invoice_items`, `payment_allocations`, `tasks`, `disputes`, `notifications`, `subscriptions`, `usage_records`, `integration_events`.

Automatic `create_all` creates missing tables on a new database. It is **not a substitute for reviewed Alembic migrations** when an existing production schema needs changing. Back up production before schema changes.

## Not yet implemented or not production-certified

- Native Android/iOS apps, app-store builds and device push notifications.
- Encrypted offline drafts, queued uploads and conflict resolution.
- Full labour/material/equipment/subcontractor rate-card engine, configurable taxes, overhead/markup policies and complete costing snapshots.
- Partial line-level customer approvals and separate scope/price approval.
- Qualified e-signature integration and legal sufficiency review.
- Secure private S3-compatible object storage, signed URLs and malware scanning. Current evidence files use local app storage; configure a persistent volume or replace with private object storage before production.
- MFA, password reset, SSO, robust token rotation, rate limiting and complete security hardening.
- QuickBooks/Xero integrations, accounting reconciliation and bank feeds.
- Subscription checkout, payment processor integration, plan enforcement and SaaS billing.
- Full report filters, source drilldowns, PDF/CSV/XLSX exports and receivables aging.
- AI document extraction, voice transcription, AI-assisted drafting and permission-aware natural-language reporting.
- Background worker/Redis, notification delivery tracking and operational escalations.
- Full automated unit, integration, tenant-isolation, end-to-end, load, migration and recovery test suites.
- US state-specific tax configuration, contract/legal compliance review, privacy policy, terms, retention and data-subject workflows.

## Production launch gate

Do not put real customer or financial data into the app until the missing controls are implemented and tested. At minimum: configure a real SMTP provider and verified sender, set `APP_ENV=production`, provide a strong `SECRET_KEY`, use Railway PostgreSQL, move evidence storage to persistent/private object storage, configure backups and verify restore, test tenant isolation and permissions, and complete a security/privacy review.
