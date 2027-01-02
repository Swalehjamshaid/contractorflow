# Project deletion fix

The project deletion endpoint now removes project-scoped records in foreign-key-safe order inside one database transaction. It includes project milestones, risks, RFIs, inspections, punch items, AI plan items, documents, estimates and estimate lines, tasks, work packages, daily reports, change orders, expenses, invoices, related invoice payments, project entries, and project audit events.

The delete remains company-scoped and requires the user to type the exact project name. On any database error the transaction is rolled back and the server logs the full traceback; the user receives a safe error message. Other projects, company records, user accounts, and global directories are not targeted.

This source-level fix must still be tested against a Railway staging database because the production schema may contain additional legacy foreign keys or custom tables not represented in this repository.
