CONTRACTORFLOW - MANUAL DATABASE RESET

This package does NOT delete data automatically during application startup or
Railway deployment. This is intentional: automatic deletion on every restart
would repeatedly erase newly created company records.

To intentionally delete ALL existing ContractorFlow application data and
recreate its tables:

1. Back up your Railway PostgreSQL database first if you may need the records.
2. Deploy this package to the ContractorFlow service.
3. Open the ContractorFlow service shell in Railway (not the PostgreSQL shell).
4. Confirm DATABASE_URL points to the PostgreSQL database you intend to reset.
5. Run:
   CONFIRM_DATABASE_RESET=DELETE_ALL_CONTRACTORFLOW_DATA python reset_database.py
6. At the prompt, type exactly:
   DELETE ALL CONTRACTORFLOW DATA

This drops and recreates ONLY tables registered in ContractorFlow's SQLAlchemy
metadata. It permanently deletes existing ContractorFlow records, including
companies, users, projects, tasks, daily reports, change orders, invoices,
payments and expenses. It does not delete the Railway PostgreSQL service,
database itself, or unrelated PostgreSQL tables.

After a successful reset, open /register and create the first company account.

BREVO:
Keep the existing BREVO_API_KEY, sender configuration and EMAIL_PROVIDER value
in Railway Variables. The reset script does not modify Brevo settings or
credentials. Email delivery must still be verified with a live email after
deployment.

All uploaded daily-report photos/PDFs are stored as PostgreSQL binary data in report_attachments, not on Railway's temporary filesystem.
