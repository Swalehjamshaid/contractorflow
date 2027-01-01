CONTRACTORFLOW DATABASE RESET - READ BEFORE RUNNING

This package does NOT erase your database automatically on startup or deployment.

To intentionally erase all ContractorFlow application data and recreate its tables:

1. Back up your Railway PostgreSQL database first.
2. Confirm DATABASE_URL points to the correct PostgreSQL service.
3. Open a Railway shell for the ContractorFlow application service.
4. Run:

   CONFIRM_DATABASE_RESET=DELETE_ALL_CONTRACTORFLOW_DATA python reset_database.py

5. Type exactly:

   DELETE ALL CONTRACTORFLOW DATA

The script drops and recreates only ContractorFlow's SQLAlchemy-managed tables:
companies, users, projects, tasks, daily_reports, change_orders, invoices,
payments, and expenses.

All existing rows in those tables will be permanently deleted. This includes
companies, users, projects, invoices, payments, and other business records.
Unrelated PostgreSQL tables are not dropped. The reset is never automatic.

After reset, register the first company owner again in the application.
