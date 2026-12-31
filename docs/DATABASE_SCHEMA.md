# ContractorFlow database schema inventory

The application uses SQLAlchemy with PostgreSQL as the intended production system of record. Every tenant-owned business table is designed with a `company_id` foreign key.

| Table | Purpose |
|---|---|
| companies | Tenant/company profile, country and base currency |
| users | Company members, role, password hash, verification and active state |
| customers | Customer contacts and payment terms |
| vendors | Vendor/subcontractor directory |
| projects | Customer projects, trade, manager, contract value and currency |
| contracts | Project contract metadata, dates, terms and currency |
| work_records | Site instruction and extra-work records |
| evidence | Uploaded file metadata and SHA-256 checksum |
| change_orders | Change-order amount, version and status |
| co_events | Submission and customer decision history |
| cost_lines | Cost line items, quantity, rate, markup and line total |
| invoices | Invoice header, amount, due date and status |
| invoice_items | Invoice line items |
| payments | Payment amount, date and reference |
| payment_allocations | Allocation of payments to invoices |
| tasks | Follow-up tasks |
| disputes | Invoice/change-order dispute records |
| notifications | In-app notification records |
| subscriptions | Subscription plan/status metadata |
| usage_records | Usage counters |
| integration_events | External integration event log |
| audit_events | Actor, action, entity and timestamp |

Money fields use SQL `NUMERIC`/SQLAlchemy `Numeric` rather than binary floating point. The current MVP does not yet implement the complete schema and business rules from the product specification; see `IMPLEMENTATION_STATUS.md`.
